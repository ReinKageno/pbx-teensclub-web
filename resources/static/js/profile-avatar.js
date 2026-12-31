(() => {
    const form = document.querySelector(".avatar-upload-form");
    if (!form) return;

    const input = form.querySelector("input[type=file]");
    const button = form.querySelector("button");
    const status = document.getElementById("avatar-status");
    const maxBytes = 2 * 1024 * 1024;
    const maxSide = 1024;

    button.addEventListener("click", () => input.click());

    input.addEventListener("change", async () => {
        const source = input.files?.[0];
        if (!source) return;
        if (source.size > maxBytes) {
            status.textContent = "Choose an image that is 2 MB or smaller.";
            input.value = "";
            return;
        }

        button.disabled = true;
        status.textContent = "Preparing your picture…";
        try {
            const bitmap = await createImageBitmap(source);
            let scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height));
            let blob;
            while (true) {
                const canvas = document.createElement("canvas");
                canvas.width = Math.max(1, Math.round(bitmap.width * scale));
                canvas.height = Math.max(1, Math.round(bitmap.height * scale));
                const context = canvas.getContext("2d", {alpha: true});
                if (!context) throw new Error("Image processing is unavailable in this browser.");
                context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
                blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
                if (!blob) throw new Error("This image could not be converted to PNG.");
                if (blob.size <= maxBytes) break;
                scale *= 0.85;
            }
            bitmap.close();

            status.textContent = "Uploading picture…";
            const upload = new FormData(form);
            upload.set("avatar", new File([blob], "avatar.png", {type: "image/png"}));
            const response = await fetch(form.action, {
                method: "POST",
                body: upload,
                credentials: "same-origin",
            });
            if (!response.ok) {
                const payload = await response.json().catch(() => ({}));
                throw new Error(payload.detail || "The picture could not be uploaded.");
            }
            window.location.reload();
        } catch (error) {
            status.textContent = error.message || "The picture could not be uploaded.";
            button.disabled = false;
            input.value = "";
        }
    });
})();
