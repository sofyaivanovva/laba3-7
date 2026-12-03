const labels = JSON.parse(document.querySelector('#labels').textContent);
const message = document.querySelector('#message');
const form = document.querySelector('#request-form');
const nextStatus = {created: 'in_progress', in_progress: 'completed', completed: 'confirmed'};
const actionText = {created: 'Взять в работу', in_progress: 'Завершить', completed: 'Подтвердить'};

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || 'Не удалось выполнить запрос');
  return body;
}

async function loadRequests() {
  const rows = await api('/api/requests');
  const tbody = document.querySelector('#requests');
  tbody.replaceChildren();
  document.querySelector('#empty').hidden = rows.length !== 0;
  for (const row of rows) {
    const tr = document.createElement('tr');
    for (const text of [row.id, row.title, labels.workTypes[row.work_type], labels.districts[row.district], labels.statuses[row.status]]) {
      const td = document.createElement('td');
      td.textContent = text;
      tr.append(td);
    }
    const action = document.createElement('td');
    if (nextStatus[row.status]) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = actionText[row.status];
      button.setAttribute('aria-label', `${actionText[row.status]}: заявка №${row.id}`);
      button.addEventListener('click', async () => {
        button.disabled = true;
        try {
          await api(`/api/requests/${row.id}/status`, {
            method: 'PATCH', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({status: nextStatus[row.status]})
          });
          await loadRequests();
          message.textContent = 'Статус обновлён.';
        } catch (error) { message.textContent = error.message; }
        finally { button.disabled = false; }
      });
      action.append(button);
    } else { action.textContent = 'Готово'; }
    tr.append(action);
    tbody.append(tr);
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button');
  button.disabled = true;
  try {
    await api('/api/requests', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(Object.fromEntries(new FormData(form)))
    });
    form.reset();
    await loadRequests();
    message.textContent = 'Заявка создана. Передача в систему обработки выполняется в фоне.';
  } catch (error) { message.textContent = error.message; }
  finally { button.disabled = false; }
});
document.querySelector('#refresh').addEventListener('click', () => loadRequests().catch(error => {message.textContent = error.message;}));
loadRequests().catch(error => {message.textContent = error.message;});
