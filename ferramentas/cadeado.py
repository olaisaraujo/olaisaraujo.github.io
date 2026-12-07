#!/usr/bin/env python3
"""Tranca ou destranca um estudo de caso com senha.

  python3 ferramentas/cadeado.py fechar projetos/ge-card-de-atleta.html
  python3 ferramentas/cadeado.py abrir  projetos/ge-card-de-atleta.html

"fechar" criptografa o conteúdo do case (tudo dentro de <main>) e põe no lugar a tela de senha.
"abrir" faz o caminho inverso, para editar o texto; depois de editar, rode "fechar" de novo.
A senha é pedida na hora (ou lida da variável CADEADO_SENHA) e nunca é gravada em arquivo.
Precisa do pacote "cryptography" (pip install cryptography). O site em si continua sem build:
o navegador destranca com o lock.js, usando a criptografia nativa (Web Crypto).
"""
import base64, getpass, html, json, os, re, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

ITER = 310_000
LOCK_JS = '<script src="../lock.js?v=1" defer></script>'
SCRIPT_RE = re.compile(r'<script src="(\.\./(?:i18n|scripts|fluid)\.js\?v=\d+)" defer></script>')
SCRIPT_LOCKED_RE = re.compile(r'<script type="text/plain" data-cs-after-unlock src="([^"]+)"></script>')
MAIN_RE = re.compile(r'(<main id="conteudo">)(.*)(</main>)', re.S)


def key(password, salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITER).derive(password.encode())


def b64(b):
    return base64.b64encode(b).decode()


_CACHE = {}


def senha(confirmar):
    if 'p' in _CACHE:
        return _CACHE['p']
    p = os.environ.get('CADEADO_SENHA') or getpass.getpass('Senha: ')
    if confirmar and not os.environ.get('CADEADO_SENHA') and getpass.getpass('Repita a senha: ') != p:
        sys.exit('As senhas não conferem.')
    if len(p) < 6:
        sys.exit('Use uma senha com pelo menos 6 caracteres.')
    _CACHE['p'] = p
    return p


def tela(lang, titulo, idx):
    pt = lang == 'pt'
    t = lambda a, b: a if pt else b
    attrs = 'data-lang-block="pt"' if pt else 'data-lang-block="en" lang="en" hidden'
    fid = f'cs-lock-{lang}'
    return f'''<div {attrs}>
        <a class="cs-back" href="../index.html#projetos">{t("todos os projetos", "all projects")} <svg class="icon" aria-hidden="true"><use href="#arrow-up-right"/></svg></a>
        <div class="cs-lock__card">
          <span class="cs-lock__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><rect x="4" y="10.5" width="16" height="10.5" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/></svg></span>
          <p class="cs-kicker">{t("Case protegido · Globo", "Protected case · Globo")}</p>
          <h1 class="cs-title">{titulo}</h1>
          <p class="cs-lead">{t("Este estudo de caso tem informações confidenciais da Globo. Digite a senha para ver o case completo.", "This case study contains confidential Globo information. Enter the password to see the full case.")}</p>
          <form class="cs-lock__form" novalidate>
            <div class="field">
              <label for="{fid}">{t("Senha", "Password")}</label>
              <div class="cs-lock__row">
                <input id="{fid}" type="password" autocomplete="current-password" required aria-describedby="{fid}-msg">
                <button class="btn btn--primary" type="submit">{t("ver case", "view case")} <svg class="icon" aria-hidden="true"><use href="#arrow-right"/></svg></button>
              </div>
              <p class="field__helper" id="{fid}-msg" data-cs-lock-msg aria-live="polite" data-wait="{t("Abrindo…", "Opening…")}" data-wrong="{t("Senha incorreta. Confira e tente de novo.", "Wrong password. Check it and try again.")}" data-nocrypto="{t("Seu navegador não conseguiu abrir o case. Tente outro navegador.", "Your browser couldn’t open the case. Try another browser.")}"></p>
            </div>
          </form>
          <p class="cs-lock__help">{t("Não tem a senha?", "Don’t have the password?")} <a href="https://wa.me/5511966239797" target="_blank" rel="noopener">{t("Me chama no WhatsApp", "Message me on WhatsApp")} <svg class="icon" aria-hidden="true"><use href="#arrow-up-right"/></svg></a></p>
        </div>
      </div>'''


def fechar(path):
    page = open(path, encoding='utf-8').read()
    if 'data-cs-lock=' in page:
        sys.exit(f'{path} já está trancado.')
    m = MAIN_RE.search(page)
    titulos = re.findall(r'<h1 class="cs-title">(.*?)</h1>', m.group(2), re.S)
    pw = senha(confirmar=True)
    salt, iv = os.urandom(16), os.urandom(12)
    data = AESGCM(key(pw, salt)).encrypt(iv, m.group(2).encode('utf-8'), None)
    payload = html.escape(json.dumps({'v': 1, 'iter': ITER, 'salt': b64(salt), 'iv': b64(iv), 'data': b64(data)}), quote=True)
    lock = (f'\n    <div class="container cs cs-lock" data-cs-lock="{payload}" hidden>\n      '
            + tela('pt', titulos[0], 0) + '\n      ' + tela('en', titulos[1] if len(titulos) > 1 else titulos[0], 1) + '\n    </div>\n  ')
    page = page[:m.start(2)] + lock + page[m.end(2):]
    page = SCRIPT_RE.sub(r'<script type="text/plain" data-cs-after-unlock src="\1"></script>', page)
    page = page.replace('<script type="text/plain" data-cs-after-unlock', LOCK_JS + '\n  <script type="text/plain" data-cs-after-unlock', 1)
    open(path, 'w', encoding='utf-8').write(page)
    print(f'trancado: {path}')


def abrir(path):
    page = open(path, encoding='utf-8').read()
    m = re.search(r'data-cs-lock="([^"]+)"', page)
    if not m:
        sys.exit(f'{path} não está trancado.')
    p = json.loads(html.unescape(m.group(1)))
    pw = senha(confirmar=False)
    try:
        inner = AESGCM(key(pw, base64.b64decode(p['salt']))).decrypt(base64.b64decode(p['iv']), base64.b64decode(p['data']), None).decode('utf-8')
    except Exception:
        sys.exit('Senha incorreta.')
    mm = MAIN_RE.search(page)
    page = page[:mm.start(2)] + inner + page[mm.end(2):]
    page = page.replace(LOCK_JS + '\n  ', '').replace(LOCK_JS, '')
    page = SCRIPT_LOCKED_RE.sub(r'<script src="\1" defer></script>', page)
    open(path, 'w', encoding='utf-8').write(page)
    print(f'destrancado: {path}')


if __name__ == '__main__':
    if len(sys.argv) < 3 or sys.argv[1] not in ('fechar', 'abrir'):
        sys.exit(__doc__)
    for f in sys.argv[2:]:
        (fechar if sys.argv[1] == 'fechar' else abrir)(f)
