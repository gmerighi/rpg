"""O progresso da conta: cada ato do jogador vira uma operação numerada, aplicada pelas regras do jogo (regras.mjs, num processo Node).

Nada é pago duas vezes: a operação já aceita responde o que respondeu, e lote, progresso e prêmio entram na mesma transação.
"""
import json
import logging
import math
import os
import queue
import secrets
import select
import shutil
import sqlite3
import subprocess
import threading
import time
from collections import deque
from pathlib import Path

from fastapi import HTTPException
from fastapi.responses import JSONResponse
from pydantic import ConfigDict, Field

from contas import Corpo, Vazio, agora, banco, rota_post
import contas

NODE = os.environ.get('FORJA_NODE') or shutil.which('node') or '/usr/bin/node'
COMANDO = [NODE, str(Path(__file__).resolve().with_name('regras.mjs'))]
ESPERA = 3  # segundos, no total, para o Node receber o pedido e responder
GUARDADOS = 200  # respostas por conta, para repetir a quem não as recebeu; um lote tem até 100
TAMANHO_SALVO = 256 * 1024
TAMANHO_LOTE = 64 * 1024
FUNDO = 32  # níveis de aninhamento aceitos no salvo
# Os atos com sorteio. Cada um é o ÚLTIMO do lote (só `talvezElite` pode vir seguido do `fotografarLuta` da mesma luta): assim nada que
# venha depois recusa o lote e desfaz o que foi sorteado. O aparelho não refaz o sorteio: recebe o salvo. testar_atos.py prova que a lista está completa.
SORTEIAM = {'talvezElite', 'vencer', 'abrirBau', 'abrirBanca', 'receber'}
# Teto de vitórias por conta. ESPERA OK
RESERVA_VITORIAS, SEGUNDOS_POR_VITORIA = 60, 6  # 600 por hora, com até 60 guardadas (aprovado em 25/12/2026)
POR_MINUTO = {'atos': 240, 'abrir': 60}  # pedidos por conta

# mensagens que o jogador pode ler. ESPERA OK
OCUPADO = 'O servidor está ocupado. Tente de novo.'
DEVAGAR = 'Muitos pedidos seguidos. Espere um pouco.'
OUTRO_APARELHO = 'A conta foi usada em outro aparelho'
FALTA = 'Falta um pedido anterior'
RECUSADO = 'O servidor não aceitou essa ação'

log = logging.getLogger('uvicorn.error')


class Motor:
    """O processo das regras: um pedido por vez, com tempo limite. Ele não guarda estado, então cair e subir de novo não perde nada."""

    def __init__(self):
        self.vez = threading.Lock()
        self.processo = self.saida = None

    def ligar(self):
        # o filho não recebe o ambiente do serviço, onde está a senha do e-mail
        ambiente = {'NODE_OPTIONS': '--max-old-space-size=128', **{k: v for k, v in os.environ.items() if k in ('PATH', 'FORJA_JOGO', 'NODE_OPTIONS')},
                    'TZ': 'America/Sao_Paulo'}
        # o stderr segue para o log do serviço: lá só chega falha de partida (pasta do jogo), porque os erros de pedido voltam pela resposta
        self.processo = subprocess.Popen(COMANDO, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=ambiente)
        os.set_blocking(self.processo.stdin.fileno(), False)  # um filho parado não prende quem escreve
        self.saida = queue.SimpleQueue()

        def ler(cano, fila):
            for linha in cano:
                fila.put(linha)
            fila.put(b'')

        threading.Thread(target=ler, args=(self.processo.stdout, self.saida), daemon=True).start()

    def desligar(self):
        if self.processo:
            self.processo.kill()
            self.processo.wait()
            self.processo = None

    def escrever(self, linha, prazo):
        cano, falta = self.processo.stdin.fileno(), memoryview(linha)
        while falta:
            sobra = prazo - time.monotonic()
            if sobra <= 0 or not select.select([], [cano], [], sobra)[1]:
                raise queue.Empty
            try:
                falta = falta[os.write(cano, falta):]
            except BlockingIOError:
                pass

    def chamar(self, pedido):
        linha = json.dumps(pedido, separators=(',', ':'), allow_nan=False).encode() + b'\n'
        if not self.vez.acquire(timeout=ESPERA):
            raise HTTPException(503, OCUPADO, headers={'Retry-After': '2'})
        try:
            for tentativa in (1, 2):  # morreu entre um pedido e outro: sobe de novo e repete, que nada foi gravado
                try:
                    if not self.processo or self.processo.poll() is not None:
                        self.desligar()
                        self.ligar()
                    prazo = time.monotonic() + ESPERA
                    self.escrever(linha, prazo)
                    resposta = self.saida.get(timeout=max(0, prazo - time.monotonic()))
                    if not resposta:
                        raise OSError
                    resposta = json.loads(resposta)
                    break
                except queue.Empty:
                    self.desligar()
                    resposta = None
                    break
                except (OSError, ValueError):
                    self.desligar()
                    resposta = None
        finally:
            self.vez.release()
        if not resposta or 'erro' in resposta:
            log.error('regras do jogo sem resposta: %s', (resposta or {}).get('erro', 'processo'))
            raise HTTPException(503, OCUPADO, headers={'Retry-After': '2'})
        return resposta


motor = Motor()
usos, trava = {}, threading.Lock()


def limitar(conta, rota):
    t = agora()
    with trava:
        fila = usos.setdefault((conta, rota), deque())
        while fila and fila[0] <= t - 60:
            fila.popleft()
        if len(fila) >= POR_MINUTO[rota]:
            raise HTTPException(429, DEVAGAR, headers={'Retry-After': '60'})
        fila.append(t)


class Operacao(Corpo):
    model_config = ConfigDict(strict=True, hide_input_in_errors=True, extra='forbid')  # valor de prêmio a mais não passa
    n: int = Field(ge=1, le=10**12)
    id: str = Field(pattern=r'^[A-Za-z0-9-]{8,64}$')
    ato: str = Field(max_length=30)
    dados: dict


class Lote(Corpo):
    model_config = ConfigDict(strict=True, hide_input_in_errors=True, extra='forbid')
    ops: list[Operacao] = Field(min_length=1, max_length=100)


class Salvo(Corpo):
    salvo: dict


def fundo_demais(valor):
    pilha = [(valor, 1)]
    while pilha:
        v, n = pilha.pop()
        if n > FUNDO:
            return True
        pilha.extend((x, n + 1) for x in (v.values() if isinstance(v, dict) else v) if isinstance(x, (dict, list)))
    return False


def texto_de(salvo):
    return json.dumps(salvo, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def ler(conta):
    """(revisao, n, aux, salvo, importado_em), do mesmo instante. Conta sem progresso tem revisao 0."""
    with banco(gravar=False) as con:
        linha = con.execute("""SELECT s.revisao, s.n, s.aux, s.dados, c.importado_em FROM contas c LEFT JOIN salvos s ON s.conta = c.id
            WHERE c.id = ?""", (conta,)).fetchone()
    if not linha:
        raise HTTPException(401, 'Entre na sua conta')
    revisao, n, aux, dados, importado = linha
    return revisao or 0, n or 0, json.loads(aux) if aux else None, json.loads(dados) if dados else None, importado


def gravar(con, conta, tem, salvo, resumo, n, aux):
    """O ÚNICO ponto que grava o progresso, dentro da transação de quem chama. `tem`: a revisão que foi lida."""
    t = agora()
    con.execute("""INSERT INTO salvos (conta, revisao, gravado_em, dados, xp, nivel, brasas, heroi, n, aux) VALUES (?,?,?,?,?,?,?,?,?,?)
        ON CONFLICT (conta) DO UPDATE SET antes_dados = dados, antes_revisao = revisao, antes_gravado_em = gravado_em, revisao = excluded.revisao,
            gravado_em = excluded.gravado_em, dados = excluded.dados, xp = excluded.xp, nivel = excluded.nivel, brasas = excluded.brasas,
            heroi = excluded.heroi, n = excluded.n, aux = excluded.aux""",
                (conta, tem + 1, t, texto_de(salvo), resumo['xp'], resumo['nivel'], resumo['brasas'], resumo['heroi'], n, texto_de(aux)))
    con.execute('UPDATE contas SET importado_em = coalesce(importado_em, ?) WHERE id = ?', (t, conta))  # começou a jogar: a importação se foi
    return t


def em_ordem(ops):
    """O primeiro ato com sorteio fora do fim do lote, ou None."""
    for i, o in enumerate(ops):
        if o.ato not in SORTEIAM or i == len(ops) - 1:
            continue
        seguinte = ops[i + 1]
        if not (o.ato == 'talvezElite' and i == len(ops) - 2 and seguinte.ato == 'fotografarLuta' and seguinte.dados == o.dados):
            return o
    return None


def vitorias(con, conta):
    """Quantas vitórias a conta ainda pode mandar agora (com fração) e o instante da conta, pelo relógio do servidor."""
    saldo, em = con.execute('SELECT vitorias_saldo, vitorias_em FROM contas WHERE id = ?', (conta,)).fetchone()
    t = contas.relogio()
    if saldo is None:
        return RESERVA_VITORIAS, t
    return min(RESERVA_VITORIAS, saldo + max(0, t - em) / SEGUNDOS_POR_VITORIA), t


def cheio(saldo):
    return JSONResponse({'detail': DEVAGAR}, 429, headers={'Retry-After': str(math.ceil((1 - saldo) * SEGUNDOS_POR_VITORIA))})


def semente_de(conta):
    """A semente do acaso da conta: gravada antes do primeiro sorteio, nunca sai do servidor."""
    with banco() as con:
        con.execute('UPDATE contas SET semente = coalesce(semente, ?) WHERE id = ?', (secrets.token_hex(32), conta))
        linha = con.execute('SELECT semente FROM contas WHERE id = ?', (conta,)).fetchone()
    if not linha:
        raise HTTPException(401, 'Entre na sua conta')
    return linha[0]


def resumido(resumo):
    return {k: resumo[k] for k in ('xp', 'nivel', 'brasas', 'moedas', 'etapa')}


def aplicar(conta, ops):
    """Aplica o lote. Lê, calcula fora da transação e só grava se ninguém gravou no meio; se gravou, refaz sobre o que ficou."""
    if any(b.n != a.n + 1 for a, b in zip(ops, ops[1:])):
        raise HTTPException(422, 'Pedido inválido')
    for _ in range(5):
        with banco(gravar=False) as con:
            con.execute('BEGIN')  # as duas consultas veem o mesmo momento
            linha = con.execute("""SELECT s.revisao, s.n, s.aux, s.dados, s.xp, s.nivel, s.brasas FROM contas c LEFT JOIN salvos s ON s.conta = c.id
                WHERE c.id = ?""", (conta,)).fetchone()
            aceitas = {n: (i, ato, r) for n, i, ato, r in con.execute('SELECT n, id, ato, resultado FROM atos WHERE conta = ? AND n BETWEEN ? AND ?',
                                                                      (conta, ops[0].n, ops[-1].n))}
        if not linha:
            raise HTTPException(401, 'Entre na sua conta')
        revisao, ultimo, aux, dados = linha[0] or 0, linha[1] or 0, linha[2], linha[3]
        salvo = json.loads(dados) if dados else None
        if ops[0].n > ultimo + 1:
            return JSONResponse({'detail': FALTA, 'n': ultimo}, 409)
        velhas = [o for o in ops if o.n <= ultimo]
        if any(aceitas.get(o.n, (None, None))[:2] != (o.id, o.ato) for o in velhas):
            return JSONResponse({'detail': OUTRO_APARELHO, 'n': ultimo}, 409)
        respostas = [{'n': o.n, 'resultado': json.loads(aceitas[o.n][2])} for o in velhas]
        novas = ops[len(velhas):]
        sorteou = any(o.ato in SORTEIAM for o in ops)
        if not novas:
            resumo = {'xp': linha[4], 'nivel': linha[5], 'brasas': linha[6], 'moedas': salvo['moedas'], 'etapa': salvo['etapa']}
            return {'n': ultimo, 'resultados': respostas, 'resumo': resumo, **({'salvo': salvo} if sorteou else {})}
        # recusas que vêm ANTES de qualquer sorteio
        fora = em_ordem(novas)
        if fora:
            return JSONResponse({'detail': RECUSADO, 'recusado': fora.n, 'motivo': 'ordem', 'n': ultimo}, 422)
        ganhas = sum(o.ato == 'vencer' for o in novas)  # no máximo uma: tem sorteio, é a última
        if ganhas:
            with banco(gravar=False) as con:
                saldo, _ = vitorias(con, conta)
            if saldo < 1:
                return cheio(saldo)  # nada muda: a luta segue aberta e o mesmo pedido vale depois
        feito = motor.chamar({'agora': contas.relogio(), 'salvo': salvo, 'aux': json.loads(aux) if aux else None,
                              'semente': semente_de(conta) if any(o.ato in SORTEIAM for o in novas) else None,
                              'ops': [{'n': o.n, 'ato': o.ato, 'dados': o.dados} for o in novas]})
        if 'recusado' in feito:  # tudo ou nada: nem os atos que passaram entram
            return JSONResponse({'detail': RECUSADO, 'recusado': novas[feito['recusado']].n, 'motivo': feito['motivo'], 'n': ultimo}, 422)
        with banco() as con:
            atual = con.execute('SELECT revisao FROM salvos WHERE conta = ?', (conta,)).fetchone()
            if (atual[0] if atual else 0) != revisao:
                continue
            fim = novas[-1].n
            try:
                t = gravar(con, conta, revisao, feito['salvo'], feito['resumo'], fim, feito['aux'])
            except sqlite3.IntegrityError:  # a conta foi apagada no meio do caminho
                raise HTTPException(401, 'Entre na sua conta') from None
            if ganhas:
                saldo, quando = vitorias(con, conta)
                con.execute('UPDATE contas SET vitorias_saldo = ?, vitorias_em = ? WHERE id = ?', (saldo - ganhas, quando, conta))
            for o, r in zip(novas, feito['resultados']):
                con.execute('INSERT INTO atos (conta, n, id, ato, resultado, em) VALUES (?,?,?,?,?,?)', (conta, o.n, o.id, o.ato, texto_de(r['resultado']), t))
                if r['ganhou']:  # só a experiência ganha jogando com a conta conta para o ranking; a coluna nunca desce
                    con.execute('INSERT INTO premios (conta, n, em, xp) VALUES (?,?,?,?)', (conta, o.n, t, r['ganhou']))
                    con.execute('UPDATE contas SET xp_ranking = xp_ranking + ?, ranking_em = ? WHERE id = ?', (r['ganhou'], contas.relogio(), conta))
                respostas.append({'n': o.n, 'resultado': r['resultado']})
            con.execute('DELETE FROM atos WHERE conta = ? AND n <= ?', (conta, fim - GUARDADOS))
        return {'n': fim, 'resultados': respostas, 'resumo': resumido(feito['resumo']), **({'salvo': feito['salvo']} if sorteou else {})}
    raise HTTPException(503, OCUPADO, headers={'Retry-After': '2'})


def montar_atos(app):
    post = rota_post(app)

    @post('/api/jogo/abrir', Vazio, logado=True)
    def abrir(p, eu, **_):
        limitar(eu['id'], 'abrir')
        with banco(gravar=False) as con:
            linha = con.execute("""SELECT c.importado_em, c.ranking_ligado, c.uf, s.n, s.dados, s.xp, s.nivel, s.brasas FROM contas c
                LEFT JOIN salvos s ON s.conta = c.id WHERE c.id = ?""", (eu['id'],)).fetchone()
        if not linha:
            raise HTTPException(401, 'Entre na sua conta')
        importado, ligado, uf, n, dados, xp, nivel, brasas = linha
        salvo = json.loads(dados) if dados else None
        resumo = {'xp': xp, 'nivel': nivel, 'brasas': brasas, 'moedas': salvo.get('moedas', 0), 'etapa': salvo.get('etapa', 0)} if salvo else None
        return {'salvo': salvo, 'n': n or 0, 'resumo': resumo, 'importacao_disponivel': importado is None, 'ranking': {'ligado': bool(ligado), 'uf': uf}}

    @post('/api/jogo/atos', Lote, limite=TAMANHO_LOTE, logado=True)
    def atos(p, eu, **_):
        limitar(eu['id'], 'atos')
        if fundo_demais([o.dados for o in p.ops]):
            raise HTTPException(422, 'Pedido inválido')
        return aplicar(eu['id'], p.ops)

    @post('/api/salvo', Salvo, limite=TAMANHO_SALVO + 1024, logado=True)
    def importar(p, eu, **_):
        """O progresso do aparelho entra uma vez só, conferido pelo próprio jogo. Não soma nada no ranking."""
        if fundo_demais(p.salvo) or type(p.salvo.get('versao')) is not int:
            raise HTTPException(422, 'Jogo salvo inválido')
        try:
            tamanho = len(texto_de(p.salvo).encode())
        except (ValueError, RecursionError):
            raise HTTPException(422, 'Jogo salvo inválido') from None
        if tamanho > TAMANHO_SALVO:
            raise HTTPException(413, 'Envio grande demais')
        usada = HTTPException(403, 'A importação já foi usada')
        revisao, n, _aux, _salvo, importado = ler(eu['id'])
        if importado is not None:
            raise usada
        feito = motor.chamar({'agora': contas.relogio(), 'importar': p.salvo})
        if 'recusado' in feito:
            raise HTTPException(422, 'Jogo salvo inválido')
        with banco() as con:
            if not con.execute('SELECT 1 FROM contas WHERE id = ? AND importado_em IS NULL', (eu['id'],)).fetchone():
                raise usada
            t = gravar(con, eu['id'], revisao, feito['salvo'], feito['resumo'], n, feito['aux'])
        return {'revisao': revisao + 1, 'gravado_em': t, 'resumo': {k: feito['resumo'][k] for k in ('xp', 'nivel', 'brasas')}}
