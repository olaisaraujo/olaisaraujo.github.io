/* Cases protegidos por senha.
   O conteúdo do case fica criptografado na própria página (AES-GCM, chave tirada da senha com PBKDF2).
   Sem a senha certa não há como ler o texto, nem pelo código-fonte.
   A página só carrega os scripts do site (marcados com data-cs-after-unlock) depois de decidir
   se mostra a tela de senha ou o case aberto. Para trancar/destrancar um case: ferramentas/cadeado.py */
(() => {
  const box = document.querySelector('[data-cs-lock]');
  if (!box) return;
  const KEY = 'olais-case-pass'; // vale para todos os cases protegidos, só nesta aba do navegador
  const b64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  const p = JSON.parse(box.dataset.csLock);

  const runScripts = () => document.querySelectorAll('script[data-cs-after-unlock]').forEach(old => {
    const s = document.createElement('script');
    s.src = old.getAttribute('src'); s.async = false;
    old.replaceWith(s);
  });

  const decrypt = async pass => {
    if (!window.crypto?.subtle) throw new Error('sem-crypto');
    const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pass), 'PBKDF2', false, ['deriveKey']);
    const key = await crypto.subtle.deriveKey({ name: 'PBKDF2', salt: b64(p.salt), iterations: p.iter, hash: 'SHA-256' },
      base, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
    const plain = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64(p.iv) }, key, b64(p.data));
    return new TextDecoder().decode(plain);
  };

  const open = html => {
    const main = box.closest('main');
    main.innerHTML = html;
    document.documentElement.classList.remove('is-locked');
    runScripts();
    if (location.hash) requestAnimationFrame(() => document.querySelector(location.hash)?.scrollIntoView());
  };

  const showForm = () => {
    document.documentElement.classList.add('is-locked');
    box.hidden = false;
    runScripts();
    box.querySelectorAll('form').forEach(form => form.addEventListener('submit', async ev => {
      ev.preventDefault();
      const input = form.querySelector('input[type="password"]');
      const msg = form.querySelector('[data-cs-lock-msg]');
      const btn = form.querySelector('button[type="submit"]');
      btn.disabled = true; msg.textContent = msg.dataset.wait;
      try {
        const html = await decrypt(input.value.trim());
        // recarrega já destrancado, para os scripts do site rodarem sobre o case (ampliar imagens, índice, animações)
        try { sessionStorage.setItem(KEY, input.value.trim()); location.reload(); return; } catch (e) {}
        open(html); // navegador sem sessionStorage: abre mesmo assim
        scrollTo(0, 0);
      } catch (e) {
        input.setAttribute('aria-invalid', 'true');
        msg.textContent = e.message === 'sem-crypto' ? msg.dataset.nocrypto : msg.dataset.wrong;
        btn.disabled = false; input.select();
      }
    }));
  };

  let saved = null;
  try { saved = sessionStorage.getItem(KEY); } catch (e) {}
  if (saved) decrypt(saved).then(open).catch(() => { try { sessionStorage.removeItem(KEY); } catch (e) {} showForm(); });
  else showForm();
})();
