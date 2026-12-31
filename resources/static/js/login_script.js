const loginForm = document.getElementById("loginForm");
const identity = document.getElementById("email");
const password = document.getElementById("password");
const togglePasswordBtn = document.getElementById("togglePassword");
const message = document.getElementById("loginMessage");
const loginBtn = document.getElementById("submitBtn");
const photoStack = document.getElementById("photoStack");
const forceFormat = false


togglePasswordBtn.addEventListener("click", () => {
    const isPassword = password.type === "password";
    password.type = isPassword ? "text" : "password";
    togglePasswordBtn.textContent = isPassword ? "Tutup" : "Lihat";
});


if (forceFormat) {
    identity.addEventListener('input', function () {
        const start = this.selectionStart;
        const end = this.selectionEnd;
        this.value = this.value.toLowerCase().replace(/\s/g, '');
        this.setSelectionRange(start, end);
    });
}


// Login submission
loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    message.style.display = "none";

    loginBtn.disabled = true;
    loginBtn.textContent = "Signing in...";

    const payload = {
        identity: loginForm.email.value.trim(),
        password: loginForm.password.value
    };

    console.log(payload);

    try {
        const response = await fetch("/api/login", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        const errorMessage = Array.isArray(data.detail)
            ? data.detail[0].msg
            : data.detail;

        if (!response.ok) {
            // If detail is an array, take the first error's message
            throw new Error(errorMessage || "Login failed.");
        }


        showMessage(
            errorMessage || "Login successful!",
            "success"
        );

        // Session cookie should be set by the backend.
        // Redirect after successful login.
        // window.location.href = "/";
        window.location.href = data.redirect_url;

    } catch (error) {
        showMessage(error.message || "Login failed. Unexpected error!", "error");
    } finally {
        loginBtn.disabled = false;
        loginBtn.textContent = "Sign In";
    }
});


function showMessage(text, type) {
    message.textContent = text;
    message.className = `login-message ${type}`;
    message.style.display = "block";
}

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