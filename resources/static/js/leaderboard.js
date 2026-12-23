(() => {
    const leaderboardUrl = "/donation/leaderboard/data?page=1";

    const rows = Array.from(document.querySelectorAll("#leaderboard-rows tr"));
    const status = document.getElementById("leaderboard-status");
    const currency = new Intl.NumberFormat("id-ID", {
        style: "currency", currency: "IDR", maximumFractionDigits: 0
    });

    function clearDonors() {
        rows.forEach(row => {
            row.querySelector(".leaderboard-name").textContent = "";
            row.querySelector(".leaderboard-total").textContent = "";
        });
    }

    async function loadLeaderboard() {
        clearDonors();
        status.textContent = "Loading leaderboard…";
        try {
            const response = await fetch(leaderboardUrl, {headers: {Accept: "application/json"}});
            if (!response.ok) throw new Error(`Leaderboard request returned HTTP ${response.status}`);
            const donors = await response.json();
            if (!Array.isArray(donors) || donors.some(donor =>
                !donor || !Number.isInteger(donor.rank) || donor.rank < 1 ||
                !Number.isFinite(donor.amount) || donor.amount < 0 ||
                (donor.display_name != null && typeof donor.display_name !== "string") ||
                (donor.username != null && typeof donor.username !== "string")
            )) throw new Error("Unexpected leaderboard data");

            donors.sort((a, b) => a.rank - b.rank).slice(0, rows.length).forEach((donor, index) => {
                rows[index].querySelector(".leaderboard-name").textContent = donor.display_name || donor.username || "Anonymous";
                rows[index].querySelector(".leaderboard-total").textContent = currency.format(donor.amount);
            });
            status.textContent = donors.length ? "" : "No eligible donors yet.";
        } catch (error) {
            clearDonors();
            console.error("Failed to load donation leaderboard:", error);
            status.textContent = "Leaderboard data is currently unavailable.";
        }
    }

    loadLeaderboard();
})();
