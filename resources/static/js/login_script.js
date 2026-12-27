const loginForm = document.getElementById("loginForm");
const identity = document.getElementById("email");
const password = document.getElementById("password");
const togglePasswordBtn = document.getElementById("togglePassword");
const message = document.getElementById("loginMessage");
const loginBtn = document.getElementById("submitBtn");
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
        const errorMessage = Array.isArray(error.detail)
            ? error.detail[0].msg
            : error.detail;
        showMessage(
            errorMessage || "Login failed. Unexpected error!",
            "error"
        );

    } finally {
        loginBtn.disabled = false;
        loginBtn.textContent = "Sign In";
    }
});


function showMessage(text, type) {
    message.textContent = text;
    message.className = type;
    message.style.display = "block";
}