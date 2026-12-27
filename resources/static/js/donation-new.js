// noinspection SpellCheckingInspection

const alternativeName = document.getElementById('alternate-name');
const alternateNameToggle = document.getElementById('use-alternate-name');
if (alternateNameToggle) {
    const nameDefault = document.getElementById('admin-name-default');
    const defaultIssuer = document.getElementById('admin-default-issuer');
    const alternateNameField = document.getElementById('alternate-name-field');
    const alternateNameInput = document.getElementById('alternate-name');
    alternateNameToggle.addEventListener('change', () => {
        const useAlternateName = alternateNameToggle.checked;
        alternateNameField.hidden = !useAlternateName;
        alternateNameInput.disabled = !useAlternateName;
        alternateNameInput.required = useAlternateName;
        nameDefault.hidden = useAlternateName;
        defaultIssuer.disabled = useAlternateName;
        if (useAlternateName) alternateNameInput.focus();
    });
}

const amountInput = document.getElementById('amount');
const presetButtons = document.querySelectorAll('.preset-button');
presetButtons.forEach((button) => {
    button.addEventListener('click', () => {
        amountInput.value = button.dataset.amount;
        presetButtons.forEach((preset) => preset.setAttribute('aria-pressed', String(preset === button)));
        amountInput.focus();
    });
});
amountInput.addEventListener('input', () => {
    presetButtons.forEach((button) => button.setAttribute('aria-pressed', String(false)));
});

const methodInput = document.getElementById('payment-method');
const minimumHelp = document.getElementById('amount-minimum');
const paymentButtons = document.querySelectorAll('.payment-button');
const currency = new Intl.NumberFormat('id-ID');

function selectPaymentMethod(button) {
    const minimum = Number(button.dataset.minimum);
    methodInput.value = button.dataset.method;
    amountInput.min = String(minimum);
    minimumHelp.textContent = `Minimum Rp${currency.format(minimum)}`;
    paymentButtons.forEach((method) => method.setAttribute('aria-pressed', String(method === button)));
    presetButtons.forEach((preset) => {
        preset.disabled = Number(preset.dataset.amount) < minimum;
        if (preset.disabled) preset.setAttribute('aria-pressed', 'false');
    });
}

paymentButtons.forEach((button) => {
    button.addEventListener('click', () => {
        selectPaymentMethod(button);
    });
});
const initialMethod = Array.from(paymentButtons).find((button) => button.dataset.method === methodInput.value)
    || paymentButtons[0];
if (initialMethod) selectPaymentMethod(initialMethod);

const donationForm = document.getElementById('donation-form');
const checkoutButton = document.getElementById('checkout-button');
const checkoutStatus = document.getElementById('checkout-status');
const showCheckoutStatus = (message) => {
    checkoutStatus.textContent = message;
    checkoutStatus.hidden = false;
};

async function refreshDonationStatus(orderId, attempts = 1) {
    const statusOrderId = orderId.replace(/([0-9a-f]{8})-([0-9a-f]{4})-([0-9a-f]{4})-([0-9a-f]{4})-([0-9a-f]{12})$/i, '$1$2$3$4$5');
    for (let attempt = 0; attempt < attempts; attempt++) {
        try {
            const response = await fetch(`/donation/midtrans/status/${encodeURIComponent(statusOrderId)}`, {
                method: 'POST',
            });
            if (!response.ok) throw new Error('Status unavailable');
            const result = await response.json();
            if (result.status !== 'pending' || attempt === attempts - 1) return result.status;
        } catch (error) {
            if (attempt === attempts - 1) return null;
        }
        await new Promise(resolve => setTimeout(resolve, 1500));
    }
    return null;
}

async function createDonation(event) {
    event.preventDefault();
    if (!donationForm.dataset.clientKey || !window.snap) {
        showCheckoutStatus('Pembayaran online belum tersedia. Silakan coba lagi nanti.');
        return;
    }

    checkoutButton.disabled = true;
    showCheckoutStatus('Menyiapkan pembayaran...');
    const payload = new FormData(donationForm);
    // Checkout only accepts donor fields.
    payload.delete('io');
    payload.delete('status');
    payload.delete('use_alternate_name');

    if (alternateNameToggle?.checked) {
        payload.set('reporter', alternativeName.value.replace(/\s+/g, ' ').trim());
    }

    try {
        const response = await fetch(donationForm.action, {
            method: 'POST',
            body: payload,
        });

        const checkout = await response.json();

        if (!response.ok) {
            const detail = checkout.detail;
            const message = Array.isArray(detail) ? detail.map(error => error.msg).join('; ') : detail;
            // noinspection ExceptionCaughtLocallyJS
            throw new Error(message);
        }

        window.snap.pay(checkout.token, {
            onSuccess: async () => {
                showCheckoutStatus('Memeriksa konfirmasi pembayaran...');
                const status = await refreshDonationStatus(checkout.order_id, 3);
                if (status === 'confirmed') {
                    showCheckoutStatus('Pembayaran berhasil. Terima kasih atas donasimu!');
                } else if (status === 'cancelled') {
                    showCheckoutStatus('Pembayaran dibatalkan. Silakan hubungi pengelola jika dana sudah terpotong.');
                } else {
                    showCheckoutStatus('Pembayaran diterima. Konfirmasi donasi masih menunggu pembaruan dari Midtrans.');
                }
            },
            onPending: async () => {
                const status = await refreshDonationStatus(checkout.order_id);
                showCheckoutStatus(status === 'confirmed'
                    ? 'Pembayaran berhasil. Terima kasih atas donasimu!'
                    : status === 'cancelled' ? 'Pembayaran dibatalkan.' : 'Pembayaran menunggu konfirmasi dari Midtrans.');
            },
            onError: async () => {
                await refreshDonationStatus(checkout.order_id);
                showCheckoutStatus('Pembayaran belum berhasil. Kamu bisa mencoba kembali.');
            },
            onClose: () => showCheckoutStatus('Popup pembayaran ditutup. Donasi tetap menunggu pembayaran.'),
        });
    } catch (error) {
        showCheckoutStatus(error.message || 'Pembayaran tidak dapat dimulai. Silakan coba lagi.');
    } finally {
        checkoutButton.disabled = false;
    }
}

async function createAdminDonation(event) {
    event.preventDefault();
    checkoutButton.disabled = true;
    showCheckoutStatus('Memproses data...');
    const payload = new FormData(donationForm);

    payload.set('use_alternate_name', String(alternateNameToggle?.checked ?? false));

    if (alternateNameToggle?.checked) {
        payload.set('reporter', alternativeName.value.replace(/\s+/g, ' ').trim());
    }

    try {
        const response = await fetch('/donation/new', {
            method: 'POST',
            body: payload,
        });
        const checkout = await response.json();
        if (!response.ok) {
            showCheckoutStatus('Tidak dapat memproses data.');
            // noinspection ExceptionCaughtLocallyJS
            throw new Error(checkout.detail || 'Tidak dapat memproses data.');
        } else {
            showCheckoutStatus('Donasi berhasil dicatat.');
        }
    } catch (error) {
        showCheckoutStatus('Tidak dapat memproses data. Silahkan coba lagi.');
    } finally {
        checkoutButton.disabled = false;
    }
}

donationForm.addEventListener('submit', async (event) => {
    const donationType = document.getElementById('donation-type');
    const donationStatus = document.getElementById('donation-status');

    if (donationType && donationStatus && (
        donationType.value !== 'income' || donationStatus.value !== 'pending'
    )) {
        await createAdminDonation(event);
    } else {
        await createDonation(event);
    }
});
