(() => {
    const rows = document.getElementById("donation-rows");
    const table = document.getElementById("donation-table-wrap");
    const message = document.getElementById("donation-message");
    const button = document.getElementById("load-donations");
    const batchSize = 50;
    const currency = new Intl.NumberFormat("id-ID", {
        style: "currency", currency: "IDR", maximumFractionDigits: 0
    });
    const dates = new Intl.DateTimeFormat("en-GB", {
        day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Jakarta"
    });
    let nextPage = 1;
    let count = 0;
    let loading = false;

    function appendDonation(donation, fragment) {
        const row = document.createElement("tr");
        const contributor = document.createElement("td");
        const name = document.createElement("span");
        name.className = "donation-name";
        name.textContent = donation.reporter || "Anonymous";
        contributor.append(name);
        if (donation.description) {
            const detail = document.createElement("span");
            detail.className = "donation-detail";
            detail.textContent = donation.description;
            contributor.append(detail);
        }
        const amount = document.createElement("td");
        amount.className = "donation-amount";
        amount.textContent = currency.format(donation.amount);
        const date = document.createElement("td");
        date.className = "donation-date";
        const parsed = new Date(donation.created_at);
        date.textContent = Number.isNaN(parsed.getTime()) ? "—" : dates.format(parsed);
        row.append(contributor, amount, date);
        fragment.append(row);
    }

    async function loadDonations() {
        if (loading) return;
        loading = true;
        button.disabled = true;
        button.hidden = false;
        button.textContent = "Loading…";
        message.textContent = "Loading donations…";
        try {
            const response = await fetch(`/donation/recent/data?page=${nextPage}`, {
                headers: {Accept: "application/json"}
            });
            // The existing endpoint returns 404 when there are no more records.
            const donations = response.status === 404 ? [] : await readDonations(response);
            const fragment = document.createDocumentFragment();
            donations.forEach(donation => appendDonation(donation, fragment));
            rows.append(fragment);
            count += donations.length;
            nextPage += 1;
            table.hidden = count === 0;
            button.hidden = donations.length < batchSize;
            button.textContent = "Load 50 more";
            message.textContent = count === 0
                ? "No confirmed donations yet."
                : `Showing ${count} donation${count === 1 ? "" : "s"}.`;
        } catch (error) {
            message.textContent = "Could not load donations. Please try again.";
            button.textContent = "Try again";
        } finally {
            loading = false;
            button.disabled = false;
        }
    }

    async function readDonations(response) {
        if (!response.ok) throw new Error("Unable to load donations");
        const data = await response.json();
        if (!Array.isArray(data)) throw new Error("Unexpected donation list");
        return data;
    }

    button.addEventListener("click", loadDonations);
    loadDonations();
})();
