(() => {
  const refresh = document.getElementById('refresh');
  if (!refresh) return;

  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'api-settings-trigger';
  button.textContent = 'API 接入';
  button.setAttribute('aria-haspopup', 'dialog');
  const controls = document.createElement('div');
  controls.className = 'reader-actions';
  refresh.before(controls);
  controls.append(refresh, button);

  const dialog = document.createElement('dialog');
  dialog.id = 'api-settings';
  dialog.setAttribute('aria-labelledby', 'api-settings-title');
  dialog.innerHTML = `
    <form autocomplete="off">
      <div class="api-settings-heading">
        <h2 id="api-settings-title">API 接入</h2>
        <button class="api-close" type="button" aria-label="关闭 API 设置">×</button>
        <p class="api-mode"></p>
      </div>
      <label for="api-endpoint">接口地址</label>
      <input id="api-endpoint" type="url" placeholder="https://api.example.com/v1" spellcheck="false" maxlength="1024" required>
      <label for="api-model">模型</label>
      <input id="api-model" type="text" spellcheck="false" maxlength="160" required>
      <label for="api-key">API 密钥</label>
      <input id="api-key" type="password" autocomplete="new-password" maxlength="4096" aria-describedby="api-key-note">
      <p id="api-key-note" class="api-key-note"></p>
      <p class="api-provider-note">支持带 JSON 输出的 OpenAI 兼容接口。</p>
      <p class="api-result" role="status"></p>
      <div class="api-dialog-actions">
        <button class="api-reset" type="button" hidden>清除配置</button>
        <button class="api-test" type="button">测试连接</button>
        <button class="api-save" type="submit">保存</button>
      </div>
    </form>`;
  document.body.append(dialog);

  const form = dialog.querySelector('form');
  const endpoint = dialog.querySelector('#api-endpoint');
  const model = dialog.querySelector('#api-model');
  const key = dialog.querySelector('#api-key');
  const keyNote = dialog.querySelector('.api-key-note');
  const mode = dialog.querySelector('.api-mode');
  const status = dialog.querySelector('.api-result');
  const close = dialog.querySelector('.api-close');
  const reset = dialog.querySelector('.api-reset');
  const test = dialog.querySelector('.api-test');
  const save = dialog.querySelector('.api-save');
  let current = null;
  let working = false;

  function describeKey() {
    if (!current) return;
    let address = '';
    try {
      const url = new URL(endpoint.value.trim());
      address = url.origin + url.pathname.replace(/\/+$/, '').replace(/\/chat\/completions$/, '').replace(/\/+$/, '');
    } catch {}
    const same = current.has_key && address === current.endpoint;
    key.placeholder = same ? '已配置 · 留空沿用' : '输入此接口的密钥';
    key.required = !same;
    keyNote.textContent = same ? '留空时沿用当前密钥。' : '请输入此接口的密钥。';
  }

  function populate(data) {
    current = data;
    mode.textContent = data.mode === 'default' ? '尚未配置模型接口' : '当前使用自定义配置';

    endpoint.value = data.endpoint;
    model.value = data.model;
    key.value = '';
    reset.hidden = data.mode === 'default';
    describeKey();
  }

  async function request(action, fields = {}) {
    const connection = await fetch('/status', { cache: 'no-store' });
    if (!connection.ok) throw new Error('未连接到本机日报。');
    const { token } = await connection.json();
    const response = await fetch('/api-settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Reader-Token': token },
      body: JSON.stringify({ action, ...fields }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || '暂时无法完成，请稍后重试。');
    return data;
  }

  function setWorking(value) {
    working = value;
    for (const control of [endpoint, model, key, reset, test, save]) {
      control.disabled = value || !current;
    }
    close.disabled = value;
  }

  async function run(action) {
    if (working) return;
    const messages = { view: '正在读取设置…', test: '正在测试连接…', save: '正在保存…', reset: '正在清除配置…' };
    const fields = action === 'save' || action === 'test' ? { endpoint: endpoint.value, model: model.value, key: key.value } : {};
    setWorking(true);
    status.textContent = messages[action];
    status.dataset.error = 'false';
    try {
      const data = await request(action, fields);
      if (action !== 'test') populate(data);
      status.textContent = { view: '', test: '连接通过，模型支持 JSON 输出。', save: '已保存，下一次刷新或提问时生效。', reset: '已清除配置。' }[action];
    } catch (error) {
      status.dataset.error = 'true';
      status.textContent = error.message || '暂时无法完成，请稍后重试。';
    } finally {
      setWorking(false);
    }
  }

  button.addEventListener('click', () => {
    current = null;
    mode.textContent = '';
    keyNote.textContent = '';
    dialog.showModal();
    run('view');
  });
  dialog.addEventListener('cancel', event => { if (working) event.preventDefault(); });
  dialog.addEventListener('close', () => {
    form.reset();
    key.value = '';
    button.focus({ preventScroll: true });
  });
  close.addEventListener('click', () => dialog.close());
  endpoint.addEventListener('input', describeKey);
  form.addEventListener('submit', event => { event.preventDefault(); run('save'); });
  test.addEventListener('click', () => { if (form.reportValidity()) run('test'); });
  reset.addEventListener('click', () => run('reset'));
})();
