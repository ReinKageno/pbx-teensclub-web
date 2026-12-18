const scrtTrig = document.getElementById('scr-btn')

if (scrtTrig) {
    const scrtPanel = scrtTrig.getElementById('scr-panel');

    let clickC = 0;
    let rTimer;

    scrtTrig.addEventListener('click', () => {
        clickC++;

        clearTimeout(rTimer);
        rTimer = setTimeout(() => {
            clickC = 0;
        }, 1000);

        if (clickC === 5) {
            scrtPanel.style.display = 'block';

        }
    })
}