const form = document.querySelector('#form');
const status = document.querySelector('#status');
const button = document.querySelector('#submit');
const storageKey = 'dz-video-notes-result-v2';
let saved = null;
let busy = false;
function render(data) {
  document.querySelector('#result').hidden = false;
  document.querySelector('#transcript').textContent = data.transcript;
  document.querySelector('#message').textContent = data.message || '';
  document.querySelector('#content').textContent = data.notes?.content || 'Конспект не получен.';
  for (const [id, key] of [['decisions', 'decisions'], ['tasks', 'tasks'], ['questions', 'open_questions']]) {
    const list = document.getElementById(id);
    list.replaceChildren();
    const items = data.notes ? (data.notes[key].length ? data.notes[key] : ['В транскрипции не указаны.']) : ['Конспект не получен.'];
    for (const text of items) { const item = document.createElement('li'); item.textContent = text; list.append(item); }
  }
}
try {
  const stored = JSON.parse(localStorage.getItem(storageKey) || 'null');
  if (stored && typeof stored.url === 'string' && typeof stored.result?.transcript === 'string') {
    render(stored.result);
    saved = stored;
    form.elements.url.value = stored.url;
    status.textContent = 'Восстановлен результат, сохранённый в этом браузере.';
  }
} catch { status.textContent = 'Не удалось прочитать сохранение браузера. Новый результат можно получить по ссылке.'; }
form.addEventListener('submit', async event => {
  event.preventDefault();
  if (busy) return;
  const url = form.elements.url.value.trim();
  if (saved?.url === url) {
    render(saved.result);
    status.textContent = 'Открыт сохранённый результат без повторного вызова API.';
    return;
  }
  busy = true;
  button.disabled = true;
  status.textContent = 'Скачиваем видео, извлекаем аудио, распознаём речь и составляем конспект…';
  try {
    const response = await fetch('/api/analyze', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({url})});
    let data;
    try { data = await response.json(); } catch { throw new Error('Сервер не вернул результат. Возможен тайм-аут Vercel; используйте более короткую запись.'); }
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Не удалось обработать ссылку.');
    render(data);
    saved = {url, result: data};
    try {
      localStorage.setItem(storageKey, JSON.stringify(saved));
      status.textContent = data.message || 'Готово. Результат сохранён в этом браузере и останется после обновления страницы.';
    } catch { status.textContent = 'Результат готов, но браузер запретил сохранение или место закончилось. После обновления он может потеряться.'; }
  } catch (error) { status.textContent = error.message; }
  finally { busy = false; button.disabled = false; }
});
