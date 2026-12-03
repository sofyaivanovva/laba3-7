const labels = JSON.parse(document.querySelector('#labels').textContent);
const message = document.querySelector('#message');
const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
const actionText = {in_progress: 'Взять в работу', completed: 'Завершить', confirmed: 'Подтвердить'};

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (response.status === 401) { window.location.assign('/login'); throw new Error('Войди снова'); }
  if (!response.ok) throw new Error(body.error || 'Не удалось выполнить запрос');
  return body;
}

async function loadRequests() {
  const rows = await api('/api/requests');
  const tbody = document.querySelector('#requests');
  tbody.replaceChildren();
  document.querySelector('#empty').hidden = rows.length !== 0;
  document.querySelector('#count').textContent = `(${rows.length})`;
  for (const row of rows) {
    const tr = document.createElement('tr');
    for (const text of [row.source_request_id ? `${row.id} (из №${row.source_request_id})` : row.id, row.title, labels.workTypes[row.work_type], labels.districts[row.district], labels.statuses[row.status]]) {
      const td = document.createElement('td');
      td.textContent = text;
      tr.append(td);
    }
    const action = document.createElement('td');
    for (const status of row.allowed_statuses) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = actionText[status];
      button.setAttribute('aria-label', `${actionText[status]}: заявка №${row.id}`);
      button.addEventListener('click', async () => {
        button.disabled = true;
        try {
          await api(`/api/requests/${row.id}/status`, {
            method: 'PATCH', headers: {'Content-Type': 'application/json', 'X-CSRF-Token': csrfToken},
            body: JSON.stringify({status})
          });
          await loadRequests();
          message.textContent = status === 'confirmed' ? 'Заявка подтверждена и больше не входит в список выполненных.' : 'Статус обновлён.';
        } catch (error) { message.textContent = error.message; }
        finally { button.disabled = false; }
      });
      action.append(button);
    }
    if (!row.allowed_statuses.length) action.textContent = 'Только просмотр';
    tr.append(action);
    tbody.append(tr);
  }
}
document.querySelector('#refresh').addEventListener('click', () => loadRequests().catch(error => { message.textContent = error.message; }));
loadRequests().catch(error => { message.textContent = error.message; });
