(() => {
  const edition = document.querySelector('meta[name="chat-edition"]')?.content;
  const articles = [...document.querySelectorAll('#library > article.story')];
  if (!edition || !articles.length) return;

  const dialog = document.createElement('dialog');
  dialog.id = 'story-chat';
  dialog.setAttribute('aria-labelledby', 'story-chat-title');
  dialog.innerHTML = `
    <div class="chat-heading">
      <div class="chat-caption">AI 对话</div>
      <button class="chat-close" type="button" aria-label="关闭对话">×</button>
      <h2 id="story-chat-title"></h2>
      <a class="chat-source" target="_blank" rel="noreferrer"></a>
    </div>
    <div class="chat-log" role="log" aria-label="对话记录" aria-live="polite"></div>
    <form class="chat-form">
      <label class="chat-label" for="story-chat-question">问题</label>
      <textarea id="story-chat-question" rows="2" maxlength="800" required></textarea>
      <button class="chat-send" type="submit">发送</button>
      <p class="chat-status" role="status"></p>
    </form>`;
  document.body.append(dialog);

  const close = dialog.querySelector('.chat-close');
  const title = dialog.querySelector('h2');
  const source = dialog.querySelector('.chat-source');
  const log = dialog.querySelector('.chat-log');
  const form = dialog.querySelector('form');
  const input = dialog.querySelector('textarea');
  const send = dialog.querySelector('.chat-send');
  const status = dialog.querySelector('.chat-status');
  const topics = new Map();
  let active = null;
  let trigger = null;

  function render(chat) {
    if (!dialog.open || active !== chat) return;
    log.replaceChildren();
    for (const message of chat.messages) {
      const body = document.createElement('p');
      body.className = message.role === 'user' ? 'chat-user' : 'chat-reply';
      body.textContent = message.content;
      log.append(body);
    }
    status.textContent = chat.pending ? 'AI 正在回答…' : chat.error;
    send.disabled = chat.pending;
    log.scrollTop = log.scrollHeight;
  }

  function openChat(article, index, button, link) {
    const job = Boolean(article.dataset.group);
    if (!topics.has(index)) {
      topics.set(index, { index, messages: [], pending: false, error: '', draft: '' });
    }
    const chat = topics.get(index);
    active = chat;
    trigger = button;
    title.textContent = article.querySelector('h3').textContent;
    source.href = link.href;
    source.textContent = link.textContent;
    input.placeholder = job ? '问一问这个岗位的要求…' : '问一问这条新闻的背景…';
    input.value = chat.draft;
    dialog.showModal();
    render(chat);
    input.focus();
  }

  for (const [index, article] of articles.entries()) {
    const link = article.querySelector('footer > a');
    if (!link) continue;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'story-ai';
    button.textContent = 'AI';
    const label = article.dataset.group ? '与 AI 聊这个岗位或招考公告' : '与 AI 聊这条新闻';
    button.title = label;
    button.setAttribute('aria-label', label);
    button.setAttribute('aria-haspopup', 'dialog');
    button.addEventListener('click', () => openChat(article, index, button, link));
    link.after(button);
  }

  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const bounds = dialog.getBoundingClientRect();
    if (event.clientX < bounds.left || event.clientX > bounds.right ||
        event.clientY < bounds.top || event.clientY > bounds.bottom) dialog.close();
  });
  dialog.addEventListener('close', () => {
    if (!dialog.open) {
      active = null;
      trigger?.focus({ preventScroll: true });
    }
  });
  input.addEventListener('input', () => { if (active) active.draft = input.value; });
  input.addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  form.addEventListener('submit', async event => {
    event.preventDefault();
    const chat = active;
    const content = input.value.trim();
    if (!chat || !content || chat.pending) return;
    chat.messages.push({ role: 'user', content });
    chat.pending = true;
    chat.error = '';
    chat.draft = '';
    input.value = '';
    render(chat);
    try {
      const connection = await fetch('/status', { cache: 'no-store' });
      if (!connection.ok) throw new Error();
      const { token } = await connection.json();
      const response = await fetch('/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Reader-Token': token },
        body: JSON.stringify({ edition, story: chat.index, messages: chat.messages.slice(-9) }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || '连接失败，请稍后重试。');
      chat.messages.push({ role: 'assistant', content: data.answer });
    } catch (error) {
      chat.messages.pop();
      chat.error = error.message || '连接失败，请稍后重试。';
      if (active === chat && !input.value) input.value = content;
      if (active !== chat && !chat.draft) chat.draft = content;
    } finally {
      chat.pending = false;
      render(chat);
      if (dialog.open && active === chat &&
          (document.activeElement === send || document.activeElement === document.body)) input.focus();
    }
  });
})();
