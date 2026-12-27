const goalForm = document.getElementById('goal-create-form');
const startDate = document.getElementById('goal-start');
const endDate = document.getElementById('goal-end');
const goalMessage = document.getElementById('goal-form-message');

function validateGoalDates() {
    endDate.min = startDate.value;
    endDate.setCustomValidity(endDate.value && endDate.value < startDate.value
        ? 'End date must be on or after the start date.' : '');
}

startDate.addEventListener('input', validateGoalDates);
endDate.addEventListener('input', validateGoalDates);
validateGoalDates();

goalForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!goalForm.reportValidity()) return;

    const fields = new FormData(goalForm);
    const name = fields.get('name').trim();
    if (!name) {
        const nameInput = document.getElementById('goal-name');
        nameInput.setCustomValidity('Enter a goal name.');
        nameInput.reportValidity();
        nameInput.addEventListener('input', () => nameInput.setCustomValidity(''), {once: true});
        return;
    }

    const button = goalForm.querySelector('button[type="submit"]');
    const method = goalForm.dataset.method || 'POST';
    const buttonLabel = button.textContent;
    button.disabled = true;
    button.textContent = method === 'PUT' ? 'Saving…' : 'Creating…';
    goalMessage.hidden = true;
    try {
        const response = await fetch(goalForm.action, {
            method,
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                name,
                description: fields.get('description').trim() || null,
                target_amount: Number(fields.get('target_amount')),
                start_date: fields.get('start_date'),
                end_date: fields.get('end_date') || null,
            }),
        });
        if (!response.ok) {
            const data = await response.json().catch(() => null);
            const detail = data?.detail;
            throw new Error(Array.isArray(detail) ? detail.map(item => item.msg).join(' ')
                : typeof detail === 'string' ? detail : 'Could not save the goal. Please try again.');
        }
        window.location.assign('/admin/goals');
    } catch (error) {
        goalMessage.textContent = error.message || 'Could not save the goal. Please try again.';
        goalMessage.hidden = false;
        button.disabled = false;
        button.textContent = buttonLabel;
    }
});
