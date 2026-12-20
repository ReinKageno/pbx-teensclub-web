(() => {
    const form = document.getElementById('ri-oracle-form');
    const input = document.getElementById('ri-oracle-code');
    const status = document.getElementById('code-status');
    const generated = document.getElementById('generated-code');
    const codeDisplay = document.getElementById('code-message');
    let currentCode = '';

    function showStatus(message, state) {
        if (!status) {
            console.error('Status element not found!');
            return;
        }

        status.textContent = message;
        status.dataset.state = state;
    }

    const wait = (ms) => new Promise(resolve => setTimeout(resolve, ms));
    let t = false

    const gBtn = document.getElementById('get-code');
    if (!gBtn) {
        gBtn.addEventListener('click', async (event) => {
            event.preventDefault();

            if (t) return;
            t = true;

            try {
                const response = await fetch('/admin/oracle-room/get-code/generate', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    }
                });

                if (!response.ok) {
                    const errorData = await response.json().catch(() => ({}));
                    // noinspection ExceptionCaughtLocallyJS
                    throw new Error(errorData.detail || `HTTP error: ${response.status}`);
                }

                codeDisplay.textContent =
                    'Code has been generated and is only usable for 5 minutes.';

                generated.hidden = false;

                showStatus('', '');

            } catch (error) {
                console.error('Failed to generate code:', error);
                showStatus(error.message, 'error');

            } finally {
                await wait(10000);
                t = false;
            }
        });
    }


    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        console.log(payload);
        try {
            const submitted = await fetch(`/admin/oracle-room/humanresource/recruit/administration`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(payload)
            })
            if (!submitted.ok) {
                showStatus('Something wrong, could it be the server, or you?.', 'error');
                return;
            }
        } catch (error) {
            console.error("Network error", error);
        }

        showStatus("200.", 'success');
        currentCode = '';
        generated.hidden = true;
        input.value = '';
    });
})();
