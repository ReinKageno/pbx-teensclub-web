(() => {
  const dialog = document.querySelector('#user-dialog');
  if (!dialog) return;

  const form = document.querySelector('#user-edit-form');
  const error = document.querySelector('#user-dialog-error');
  const statusButton = document.querySelector('#status-button');
  const deleteButton = document.querySelector('#delete-user-button');
  const statusDescription = document.querySelector('#status-description');
  let selectedUser = null;

  const showError = (message) => { error.textContent = message || ''; };
  const request = async (url, options) => {
    const response = await fetch(url, options);
    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || 'Unable to update this account.');
    }
    return response;
  };

  document.querySelectorAll('.manage-user').forEach((button) => {
    button.addEventListener('click', () => {
      selectedUser = button.dataset;
      form.elements.username.value = selectedUser.username;
      form.elements.display_name.value = selectedUser.displayName;
      form.elements.password.value = '';
      document.querySelector('#dialog-user-title').textContent = `Manage @${selectedUser.username}`;
      const suspended = selectedUser.status === 'suspended';
      statusButton.textContent = suspended ? 'Activate account' : 'Suspend account';
      statusDescription.textContent = suspended ? 'This user cannot sign in.' : 'This user can sign in normally.';
      const isSelf = selectedUser.self === 'true';
      statusButton.hidden = isSelf;
      deleteButton.hidden = isSelf;
      showError('');
      dialog.showModal();
    });
  });

  document.querySelector('.dialog-close').addEventListener('click', () => dialog.close());
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const payload = {
      username: form.elements.username.value.trim(),
      display_name: form.elements.display_name.value.trim(),
    };
    if (form.elements.password.value) payload.password = form.elements.password.value;
    try {
      await request(`/admin/users/${encodeURIComponent(selectedUser.userId)}`, {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
      });
      window.location.reload();
    } catch (err) { showError(err.message); }
  });

  statusButton.addEventListener('click', async () => {
    const nextStatus = selectedUser.status === 'suspended' ? 'active' : 'suspended';
    try {
      await request(`/admin/users/${encodeURIComponent(selectedUser.userId)}`, {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status: nextStatus }),
      });
      window.location.reload();
    } catch (err) { showError(err.message); }
  });

  deleteButton.addEventListener('click', async () => {
    if (!window.confirm(`Delete @${selectedUser.username}? This cannot be undone.`)) return;
    try {
      await request(`/admin/users/${encodeURIComponent(selectedUser.userId)}`, { method: 'DELETE' });
      window.location.reload();
    } catch (err) { showError(err.message); }
  });
})();
