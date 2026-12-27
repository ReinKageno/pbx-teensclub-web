
const wheel = document.getElementById("photoWheel");
const viewport = document.getElementById("wheelViewport");
const items = document.querySelectorAll(".wheel-item");
const caption = document.getElementById("wheelText");

const totalItems = items.length;
const angleStep = 360 / totalItems;
const radius = 360;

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

// Configuration
const IDLE_SPEED = 6;       // Degrees per second
const SCROLL_SPEED = 0.3;
const SMOOTHNESS = 8;
const ALIGN_SPEED = 5;

// State
let rotation = 0;
let targetRotation = 0;

let activeIndex = -1;
let isHovering = false;
let isAligning = false;
let scrollTimeout = null;

let lastTime = 0;

// Position photos around the wheel
items.forEach((item, index) => {
    const angle = index * angleStep;

    item.style.transform =
        `rotate(${angle}deg) translateY(-${radius}px)`;
});

// Find the nearest aligned rotation
function getNearestAlignment(angle) {
    return Math.round(angle / angleStep) * angleStep;
}

// Mouse enters
viewport.addEventListener("mouseenter", () => {
    isHovering = true;
    isAligning = true;

    targetRotation = getNearestAlignment(rotation);
});

// Mouse leaves
viewport.addEventListener("mouseleave", () => {
    isHovering = false;
    isAligning = false;
});

// Mouse wheel
viewport.addEventListener("wheel", (event) => {
    event.preventDefault();

    isAligning = false;

    const delta = Math.max(
        -100,
        Math.min(100, event.deltaY)
    );

    targetRotation += delta * SCROLL_SPEED;

    // Reset alignment timer
    clearTimeout(scrollTimeout);

    scrollTimeout = setTimeout(() => {
        if (isHovering) {
            targetRotation = getNearestAlignment(rotation);
            isAligning = true;
        }
    }, 250);

}, { passive: false });

// Animation loop
function animate(time) {
    if (!lastTime) lastTime = time;

    const delta = Math.min(
        (time - lastTime) / 1000,
        0.05
    );

    lastTime = time;

    if (!isHovering) {
        // Slow clockwise idle rotation
        targetRotation += IDLE_SPEED * delta;
    }

    // Smooth interpolation
    const smoothness = isAligning
        ? ALIGN_SPEED
        : SMOOTHNESS;

    const factor = 1 - Math.exp(-smoothness * delta);

    rotation += (targetRotation - rotation) * factor;

    // Finish alignment precisely
    if (
        isAligning &&
        Math.abs(targetRotation - rotation) < 0.05
    ) {
        rotation = targetRotation;
        isAligning = false;
    }

    // Apply rotation
    wheel.style.transform = `rotate(${rotation}deg)`;

    // Update caption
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

async function updateLoginButton() {
    const response = await fetch("/auth/session", {
        credentials: "same-origin"
    });

    const data = await response.json();

    if (data.authenticated) {
        document.getElementById("loginButton")?.remove();
    }
}

await updateLoginButton();