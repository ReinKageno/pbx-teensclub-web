(() => {
  const dialog = document.querySelector('.donation-dialog');
  if (!dialog) return;

  const details = dialog.querySelector('.detail-grid');
  const viewActions = dialog.querySelector('#donation-view-actions');
  const form = dialog.querySelector('#donation-edit-form');
    if (!details || !viewActions || !form) return;
  const errorMessage = form.querySelector('.edit-error');
    const reporterInput = form.elements.reporter;
    const reporterAccountNote = form.querySelector('.reporter-account-note');
  const amountInput = form.elements.amount;
  const descriptionInput = form.elements.description;
  const paymentMethodInput = form.elements.payment_method;
  const ioInput = form.elements.io;
  const statusInput = form.elements.status;

  const selectRow = (row) => {
    dialog.dataset.donationId = row.dataset.id;
      reporterInput.value = row.dataset.reporter || '';
      reporterInput.placeholder = row.dataset.reporter || 'Reporter';
      const reporterIsLinked = row.dataset.reporterEditable === 'false';
      reporterInput.disabled = reporterIsLinked;
      reporterAccountNote.hidden = !reporterIsLinked;
    amountInput.value = row.dataset.amountRaw || '';
      amountInput.placeholder = row.dataset.amountRaw || 'Amount';
    descriptionInput.value = row.dataset.description || '';
      descriptionInput.placeholder = 'Enter a message';
      const payment = row.dataset.paymentRaw ?? row.dataset.payment ?? '';
      paymentMethodInput.querySelectorAll('[data-existing-method]').forEach((option) => option.remove());
      if (payment && !Array.from(paymentMethodInput.options).some((option) => option.value === payment)) {
          const option = new Option(payment, payment);
          option.dataset.existingMethod = 'true';
          paymentMethodInput.add(option);
      }
      paymentMethodInput.value = payment;
    ioInput.value = (row.dataset.type || '').toLowerCase();
    statusInput.value = (row.dataset.status || 'pending').toLowerCase();
    errorMessage.textContent = '';
  };

  // Capture row activation before the details handler opens the dialog.
  document.addEventListener('click', (event) => {
    const row = event.target.closest?.('.donation-row');
    if (row) selectRow(row);
  }, true);
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    const row = event.target.closest?.('.donation-row');
    if (row) selectRow(row);
  }, true);

  dialog.querySelector('#edit-donation-button').addEventListener('click', () => {
    viewActions.hidden = true;
    details.hidden = true;
    form.hidden = false;
      (reporterInput.disabled ? amountInput : reporterInput).focus();
  });

  dialog.querySelector('#cancel-donation-edit').addEventListener('click', () => {
    form.hidden = true;
    details.hidden = false;
    viewActions.hidden = false;
  });
  dialog.addEventListener('close', () => {
    form.hidden = true;
    details.hidden = false;
    viewActions.hidden = false;
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const saveButton = form.querySelector('[type="submit"]');
    saveButton.disabled = true;
    errorMessage.textContent = '';
    try {
        const response = await fetch(`/donation/edit?donation_id=${encodeURIComponent(dialog.dataset.donationId)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          amount: Number(amountInput.value),
          description: descriptionInput.value,
          payment_method: paymentMethodInput.value.trim(),
          io: ioInput.value,
          status: statusInput.value,
            ...(!reporterInput.disabled ? {reporter: reporterInput.value.trim()} : {}),
        }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || 'Unable to save donation changes.');
      }
      window.location.reload();
    } catch (error) {
      errorMessage.textContent = error.message;
    } finally {
      saveButton.disabled = false;
    }
  });
})();
