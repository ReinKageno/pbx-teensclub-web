const prototypeNotice = document.getElementById('prototype-notice');
const closePrototypeNotice = document.getElementById('prototype-notice-continue');
if (typeof prototypeNotice.showModal === 'function') {
    prototypeNotice.showModal();
    prototypeNotice.addEventListener('cancel', (event) => event.preventDefault());
    closePrototypeNotice.addEventListener('click', () => prototypeNotice.close());
} else {
    prototypeNotice.setAttribute('open', '');
    closePrototypeNotice.addEventListener('click', () => {
        prototypeNotice.removeAttribute('open');
    });
}

const experimentalWarning = document.getElementById('open-notice');
experimentalWarning.addEventListener('click', () => {
    prototypeNotice.showModal();
})
