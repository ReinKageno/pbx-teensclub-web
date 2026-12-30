const registerForm = document.getElementById("registerForm");
const passwordInput = document.getElementById("password");
const confirmPasswordInput = document.getElementById("confirmPassword");
const toggleButtons = document.querySelectorAll(".toggle-btn");
const errorMessage = document.getElementById("errorMessage");
const registerBtn = document.getElementById("submitBtn");
const photoStack = document.getElementById("photoStack");
const usernameInput = document.getElementById("username");
const usernameError = document.getElementById("usernameError");

function validateUsername() {
    const start = usernameInput.selectionStart;
    const end = usernameInput.selectionEnd;
    usernameInput.value = usernameInput.value.toLowerCase().replace(/\s/g, '_');
    usernameInput.setSelectionRange(start, end);
    const isValid = /^[a-zA-Z0-9_.-]*$/.test(usernameInput.value);
    usernameError.hidden = isValid;
    usernameInput.setAttribute("aria-invalid", String(!isValid));
    return isValid;
}

usernameInput.addEventListener("input", () => {
    validateUsername();
});

toggleButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
        const targetId = btn.getAttribute("data-target");
        const targetInput = document.getElementById(targetId);
        const isPassword = targetInput.type === "password";
        targetInput.type = isPassword ? "text" : "password";
        btn.textContent = isPassword ? "Tutup" : "Lihat";
    });
});

registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorMessage.textContent = "";

    if (!validateUsername()) {
        usernameInput.focus();
        return;
    }

    const password = passwordInput.value;
    const confirmPassword = confirmPasswordInput.value;

    if (password.length < 8) {
        errorMessage.textContent = "Password minimal 8 karakter.";
        errorMessage.style.display = "block";
        return;
    }

    if (password !== confirmPassword) {
        errorMessage.textContent = "Password dan konfirmasi password tidak sama.";
        errorMessage.style.display = "block";
        return;
    }

    if (!registerForm.display_name.reportValidity()) {
        return;
    }

    const payload = {
        username: registerForm.username.value.trim(),
        email: registerForm.email.value.trim(),
        password: registerForm.password.value,
        display_name: registerForm.display_name.value.trim()
    };

    registerBtn.disabled = true;
    errorMessage.style.display = "none";
    registerBtn.textContent = "Memproses...";

    try {
        const response = await fetch("/api/register", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        const responseMessage = Array.isArray(data.detail)
            ? data.detail[0]?.msg
            : data.detail;

        if (!response.ok) {
            throw new Error(responseMessage || "Register failed.");
        }

        if (data.redirect_url) {
            window.location.href = data.redirect_url;
        } else {
            throw new Error("Register succeeded, but no redirect was provided.");
        }
    } catch (error) {
        errorMessage.textContent = error.message || "Gagal terhubung ke server. Silakan coba lagi.";
        errorMessage.style.display = "block";
    } finally {
        registerBtn.disabled = false;
        registerBtn.textContent = "Register";
    }
});

if (photoStack) {
    const cards = Array.from(photoStack.querySelectorAll(".polaroid-card"));
    let frontIndex = 0;
    let autoSlideTimer = null;

    function updateStackPositions() {
        cards.forEach((card, index) => {
            card.classList.remove("pos-0", "pos-1", "pos-2", "pos-hidden");
            const relativePos = (index - frontIndex + cards.length) % cards.length;

            if (relativePos === 0) {
                card.classList.add("pos-0");
            } else if (relativePos === 1) {
                card.classList.add("pos-1");
            } else if (relativePos === 2) {
                card.classList.add("pos-2");
            } else {
                card.classList.add("pos-hidden");
            }
        });
    }

    function nextCard() {
        frontIndex = (frontIndex + 1) % cards.length;
        updateStackPositions();
    }

    function startAutoSlide() {
        clearInterval(autoSlideTimer);
        autoSlideTimer = setInterval(nextCard, 4000);
    }

    photoStack.addEventListener("click", () => {
        nextCard();
        startAutoSlide();
    });

    updateStackPositions();
    startAutoSlide();
}
