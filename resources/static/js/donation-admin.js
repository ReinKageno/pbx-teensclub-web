const extraFieldBtn = document.getElementById('toggle-advanced-field');
const extraField = document.getElementById('advanced-field');
extraFieldBtn.addEventListener('click', () => {
    const isExpanded = extraFieldBtn.getAttribute('aria-expanded') === 'true';
    extraFieldBtn.setAttribute('aria-expanded', String(!isExpanded));
    extraField.hidden = isExpanded;
    extraFieldBtn.classList.toggle('group-label-active', !isExpanded);
})
