const API_URL = "http://127.0.0.1:8000";

async function getTransactions() {
    const response = await fetch(`${API_URL}/transactions`);
    const data = await response.json();

    console.log(data);
}

getTransactions();