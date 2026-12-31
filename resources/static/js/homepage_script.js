
const wheel = document.getElementById("photoWheel");
const viewport = document.getElementById("wheelViewport");
const items = document.querySelectorAll(".wheel-item");
const caption = document.getElementById("wheelText");

const totalItems = items.length;
const angleStep = 360 / totalItems;

const captions = [
    "Momen seru perjalanan bersama tim.",
    "Kegiatan belajar di luar ruangan.",
    "Foto bersama saat istirahat.",
    "Persiapan sebelum keberangkatan.",
    "Cerita singkat dari peserta trip.",
    "Bermain Bersama",
    "Subscribe Mas Zaviro",
    "Follow @zaviges_11 & @designator_31",
    "Mberoh lah",
    "Dokumentasi penutupan acara."
];

const IDLE_SPEED = 6;       // Degrees per second
const SCROLL_SPEED = 0.3;
const SMOOTHNESS = 8;
const ALIGN_SPEED = 3;

let rotation = 0;
let targetRotation = 0;

let activeIndex = -1;
let isHovering = false;
let isAligning = false;
let scrollTimeout = null;

let lastTime = 0;

items.forEach((item, index) => {
    const angle = index * angleStep;

    item.style.transform =`
        rotate(${angle}deg)
        translateY(calc(-1 * var(--wheel-radius)))
    `;
});

function getNearestAlignment(angle) {
    return Math.round(angle / angleStep) * angleStep;
}

viewport.addEventListener("mouseenter", () => {
    isHovering = true;
    isAligning = true;

    targetRotation = getNearestAlignment(rotation);
});

viewport.addEventListener("mouseleave", () => {
    isHovering = false;
    isAligning = false;
});

viewport.addEventListener("wheel", (event) => {
    event.preventDefault();

    isAligning = false;

    const delta = Math.max(
        -100,
        Math.min(100, event.deltaY)
    );

    targetRotation += delta * SCROLL_SPEED;

    clearTimeout(scrollTimeout);

    scrollTimeout = setTimeout(() => {
        if (isHovering) {
            targetRotation = getNearestAlignment(rotation);
            isAligning = true;
        }
    }, 250);

}, { passive: false });

function animate(time) {
    if (!lastTime) lastTime = time;

    const delta = Math.min(
        (time - lastTime) / 1000,
        0.05
    );

    lastTime = time;

    if (!isHovering) {
        // slow clockwise idle rotation
        targetRotation += IDLE_SPEED * delta;
    }

    const smoothness = isAligning
        ? ALIGN_SPEED
        : SMOOTHNESS;

    const factor = 1 - Math.exp(-smoothness * delta);

    rotation += (targetRotation - rotation) * factor;

    if (
        isAligning &&
        Math.abs(targetRotation - rotation) < 0.05
    ) {
        rotation = targetRotation;
        isAligning = false;
    }

    wheel.style.transform = `rotate(${rotation}deg)`;

    // update caption
    const index = (
        Math.round(-rotation / angleStep) % totalItems
        + totalItems
    ) % totalItems;

    if (index !== activeIndex) {
        activeIndex = index;

        if (caption && captions[index]) {
            caption.textContent = captions[index];
        }
    }

    requestAnimationFrame(animate);
}

requestAnimationFrame(animate);