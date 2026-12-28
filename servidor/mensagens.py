"""Os dois e-mails do jogo: confirmar a inscrição e dar as boas-vindas. Nada do que a pessoa digitou entra no corpo,
menos no recado do site (recado), que só vai para o dono do jogo e em texto puro."""
from email.message import EmailMessage

MOLDE = """<!doctype html>
<html lang="pt-BR"><body style="margin:0;background:#0a0708">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#0a0708"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#1a1113" style="max-width:560px;border:1px solid #6b4f2a">
{imagem}<tr><td style="padding:28px 28px 32px;font-family:'Trebuchet MS',Verdana,sans-serif;font-size:17px;line-height:1.5;color:#f0e4cf">
<h1 style="margin:0 0 18px;font-family:Georgia,serif;font-weight:400;font-size:29px;line-height:1.15;color:#f2c46b">{titulo}</h1>
{paragrafos}
<p style="margin:26px 0 0"><a href="{link}" style="display:inline-block;background:#ff9438;color:#1a0d06;font-weight:700;text-decoration:none;padding:13px 28px;border-radius:3px">{botao}</a></p>
{rodape}</td></tr></table></td></tr></table></body></html>
"""


def montar(assunto, titulo, paragrafos, botao, link, imagem='', rodape=None):
    m = EmailMessage()
    m['Subject'] = assunto
    m['Auto-Submitted'] = 'auto-generated'
    texto = [titulo, *paragrafos, f'{botao}: {link}']
    pe = ''
    if rodape:
        texto.append(f'{rodape[0]}: {rodape[1]}')
        pe = f'<p style="margin:30px 0 0;font-size:14px"><a href="{rodape[1]}" style="color:#b9a88c">{rodape[0]}</a></p>\n'
        m['List-Unsubscribe'] = f'<{rodape[1]}>'
    m.set_content('\n\n'.join(texto) + '\n')
    m.add_alternative(MOLDE.format(
        titulo=titulo, botao=botao, link=link, rodape=pe,
        paragrafos='\n'.join(f'<p style="margin:0 0 14px">{p}</p>' for p in paragrafos),
        imagem=f'<tr><td><img src="{imagem}" width="560" alt="" style="display:block;width:100%;height:auto"></td></tr>\n' if imagem else ''), subtype='html')
    return m


def confirmacao(site, token):
    return montar('Confirme sua inscrição: A Última Forja', 'Confirme sua inscrição',
                  ['Falta um passo para receber as novidades do jogo A Última Forja.', 'O link vale por 48 horas. Se não foi você, ignore este e-mail.'],
                  'Confirmar', f'{site}/novidades.html#confirmar={token}')


def boas_vindas(site, codigo):
    return montar('Boas-vindas ao mundo da Forja', 'Boas-vindas ao mundo da Forja',
                  ['O Ceifador partiu a última chama do mundo, e as forjas se apagaram, cidade por cidade.', 'Só quatro ainda têm fogo. E vão atrás de cada brasa.', 'A partir de agora, você recebe aqui as novidades do jogo.'],
                  'Jogar', f'{site}/jogar/', imagem=f'{site}/img/email-forja.jpg', rodape=('Cancelar inscrição', f'{site}/novidades.html#cancelar={codigo}'))


def novidade(site, codigo, e):
    """Uma edição das novidades (novidades.py): o texto vem do arquivo aprovado."""
    return montar(e['assunto'], e['titulo'], e['paragrafos'], e['botao'], f'{site}/jogar/', imagem=f'{site}/img/email-forja.jpg',
                  rodape=('Cancelar inscrição', f'{site}/novidades.html#cancelar={codigo}'))


def recado(texto, email=''):
    m = EmailMessage()
    m['Subject'] = 'Mensagem do site: A Última Forja'
    if email:
        m['Reply-To'] = email
    m.set_content(f'{texto}\n\nE-mail: {email or "não informado"}\n')
    return m


# ---- contas (contas.py) ----

def conta_confirmar(site, token):
    return montar('Confirme sua conta: A Última Forja', 'Confirme sua conta',
                  ['Falta um passo para criar sua conta no jogo A Última Forja.', 'O link vale por 48 horas. Se não foi você, ignore este e-mail.'],
                  'Confirmar', f'{site}/conta.html#confirmar={token}')


def conta_ja_existe(site):
    return montar('Você já tem uma conta: A Última Forja', 'Você já tem uma conta',
                  ['Alguém pediu uma conta nova com este e-mail, e ele já tem uma. Nada mudou.', 'Se foi você e esqueceu a senha, peça a troca. Se não foi, ignore este e-mail.'],
                  'Abrir minha conta', f'{site}/conta.html')


def conta_senha(site, token):
    return montar('Troque sua senha: A Última Forja', 'Troque sua senha',
                  ['Recebemos um pedido para trocar a senha da sua conta.', 'O link vale por 1 hora e só funciona uma vez. Se não foi você, ignore este e-mail: a senha continua a mesma.'],
                  'Trocar a senha', f'{site}/conta.html#senha={token}')


def conta_apagar(site, token):
    return montar('Apagar sua conta: A Última Forja', 'Apagar sua conta',
                  ['Recebemos um pedido para apagar sua conta. O jogo salvo nela também será apagado, e não há como recuperar.', 'O link vale por 1 hora. Se não foi você, ignore este e-mail: nada será apagado.'],
                  'Apagar a conta', f'{site}/conta.html#apagar={token}')
