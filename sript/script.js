// Initialer Datenbestand
let transactions = [
    { id: 1, name: "Gehalt", amount: 2850.00, type: "income", date: "01.11.2026", account: "Girokonto Hauptbank", isFixed: true },
    { id: 2, name: "Miete & Nebenkosten", amount: 850.00, type: "expense", date: "02.11.2026", account: "Girokonto Hauptbank", isFixed: true },
    { id: 3, name: "Supermarkt Einkauf", amount: 124.50, type: "expense", date: "05.11.2026", account: "Kreditkarte", isFixed: false },
    { id: 4, name: "Strom & Internet", amount: 95.00, type: "expense", date: "10.11.2026", account: "Girokonto Hauptbank", isFixed: true }
];

let currentSavings = 1200;
let targetSavings = 3000;
let isAlertSimulated = false;

const banks = [
    { name: "NeoBank Direct", rating: 4.8, friendliness: "Sehr hoch", fee: "0,00 € / Mo.", highlight: "Kostenloses Unterkonto & KI-Sparen", tags: ["Gratis", "App-First"] },
    { name: "Sparda Smart", rating: 4.5, friendliness: "Hoch", fee: "1,50 € / Mo.", highlight: "Faire Konditionen & Gute Beratung", tags: ["Regional", "Service"] },
    { name: "Ethik Capital Bank", rating: 4.2, friendliness: "Sehr hoch", fee: "3,00 € / Mo.", highlight: "Nachhaltiges Banking mit Impact", tags: ["ESG", "Green"] }
];

const subscriptions = [
    { name: "Netflix Premium", amount: "17,99 € / Mo.", renewDate: "15.12.2026", status: "Aktiv" },
    { name: "Fitnessstudio", amount: "29,90 € / Mo.", renewDate: "31.12.2026", status: "Kündbar" }
];

// App-Initialisierung
document.addEventListener('DOMContentLoaded', () => {
    updateDashboard();
    renderBanks();
    renderSubscriptions();
});

// Tab Wechsel Logik
function switchTab(tabName) {
    document.querySelectorAll('section[id^="content-"]').forEach(el => el.classList.add('hidden'));
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
        btn.classList.add('text-slate-300');
    });

    const activeSection = document.getElementById(`content-${tabName}`);
    const activeTabBtn = document.getElementById(`tab-${tabName}`);

    if (activeSection) activeSection.classList.remove('hidden');
    if (activeTabBtn) {
        activeTabBtn.classList.add('active');
        activeTabBtn.classList.remove('text-slate-300');
    }
}

// Dashboard-Werte neu berechnen & rendern
function updateDashboard() {
    let income = 0;
    let expenses = 0;
    let fixedCosts = 0;

    transactions.forEach(t => {
        if (t.type === 'income') {
            income += t.amount;
        } else {
            expenses += t.amount;
            if (t.isFixed) fixedCosts += t.amount;
        }
    });

    document.getElementById('totalIncomeDisplay').innerText = formatEuro(income);
    document.getElementById('totalExpenseDisplay').innerText = formatEuro(expenses);
    document.getElementById('fixedCostsDisplay').innerText = formatEuro(fixedCosts);
    document.getElementById('emergencyFundDisplay').innerText = formatEuro(currentSavings);

    document.getElementById('incomeSubtext').innerText = `${transactions.filter(t => t.type === 'income').length} Einnahme(n) diesen Monat`;

    renderTransactions();
    updateSavingsProgress();
}

function renderTransactions() {
    const tbody = document.getElementById('transactionTableBody');
    if (transactions.length === 0) {
        tbody.innerHTML = `<tr><td colspan="4" class="py-4 text-center text-xs text-slate-400">Keine Buchungen vorhanden.</td></tr>`;
        return;
    }

    tbody.innerHTML = transactions.map(t => `
        <tr class="hover:bg-slate-50/50 dark:hover:bg-slate-800/50 transition">
            <td class="py-3 font-medium text-slate-900 dark:text-white">
                <div class="flex items-center gap-2">
                    <span class="w-2 h-2 rounded-full ${t.type === 'income' ? 'bg-emerald-500' : 'bg-rose-500'}"></span>
                    ${t.name}
                </div>
            </td>
            <td class="py-3 text-slate-500 dark:text-slate-400 text-xs">${t.date}</td>
            <td class="py-3 text-slate-500 dark:text-slate-400 text-xs">${t.account}</td>
            <td class="py-3 text-right font-semibold ${t.type === 'income' ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-900 dark:text-white'}">
                ${t.type === 'income' ? '+' : '-'} ${formatEuro(t.amount)}
            </td>
        </tr>
    `).join('');
}

// Sparziel Logik
function addSavings(amount) {
    currentSavings += amount;
    updateSavingsProgress();
}

function resetSavings() {
    currentSavings = 1200;
    updateSavingsProgress();
}

function updateSavingsProgress() {
    const percentage = Math.min(Math.round((currentSavings / targetSavings) * 100), 100);
    const remaining = Math.max(targetSavings - currentSavings, 0);

    document.getElementById('currentSavingsText').innerText = formatEuro(currentSavings);
    document.getElementById('targetSavingsText').innerText = ` / ${formatEuro(targetSavings)}`;
    document.getElementById('savingsProgressBar').style.width = `${percentage}%`;
    document.getElementById('progressPercentageText').innerText = `${percentage}% erreicht`;
    document.getElementById('remainingSavingsText').innerText = `Noch ${formatEuro(remaining)} verbleibend`;
    document.getElementById('emergencyFundDisplay').innerText = formatEuro(currentSavings);
}

// Warnung simulieren
function toggleAlertDemo() {
    const banner = document.getElementById('warningBanner');
    const icon = document.getElementById('warningIcon');
    const title = document.getElementById('warningTitle');
    const badge = document.getElementById('warningBadge');
    const text = document.getElementById('warningText');

    isAlertSimulated = !isAlertSimulated;

    if (isAlertSimulated) {
        banner.className = "bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 rounded-2xl p-4 sm:p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 shadow-sm transition-all duration-300";
        icon.className = "w-12 h-12 rounded-xl bg-amber-100 dark:bg-amber-900/60 text-amber-600 dark:text-amber-400 flex items-center justify-center text-xl shrink-0";
        icon.innerHTML = '<i class="fa-solid fa-triangle-exclamation"></i>';
        title.innerText = "Frühwarnsystem: Liquiditätsengpass droht!";
        badge.className = "bg-amber-200 dark:bg-amber-900 text-amber-800 dark:text-amber-300 text-xs px-2.5 py-0.5 rounded-full font-semibold";
        badge.innerText = "Achtung";
        text.innerText = "Warnung: Hohe anstehende Fixkosten am 15. November. Dein Gehaltseingang deckt die Ausgaben knapp ab.";
    } else {
        banner.className = "bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 rounded-2xl p-4 sm:p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 shadow-sm transition-all duration-300";
        icon.className = "w-12 h-12 rounded-xl bg-emerald-100 dark:bg-emerald-900/60 text-emerald-600 dark:text-emerald-400 flex items-center justify-center text-xl shrink-0";
        icon.innerHTML = '<i class="fa-solid fa-shield-halved"></i>';
        title.innerText = "Frühwarnsystem: Status Optimal";
        badge.className = "bg-emerald-200 dark:bg-emerald-900 text-emerald-800 dark:text-emerald-300 text-xs px-2.5 py-0.5 rounded-full font-semibold";
        badge.innerText = "Sicher";
        text.innerText = "Keine Engpässe prognostiziert. Dein Liquiditäts-Puffer deckt deine Fixkosten ab.";
    }
}

// Banken rendern & filtern
function renderBanks(filterText = '') {
    const grid = document.getElementById('bankCardsGrid');
    const filtered = banks.filter(b => b.name.toLowerCase().includes(filterText.toLowerCase()));

    grid.innerHTML = filtered.map(b => `
        <div class="border border-slate-200 dark:border-slate-700 rounded-2xl p-5 hover:shadow-md transition bg-white dark:bg-slate-800/60 flex flex-col justify-between">
            <div>
                <div class="flex justify-between items-start mb-3">
                    <h3 class="font-bold text-slate-900 dark:text-white text-lg">${b.name}</h3>
                    <span class="bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 text-xs font-semibold px-2 py-1 rounded-md flex items-center gap-1">
                        <i class="fa-solid fa-star text-amber-400"></i> ${b.rating}
                    </span>
                </div>
                <p class="text-xs text-slate-500 dark:text-slate-400 mb-4">${b.highlight}</p>
                <div class="space-y-2 text-xs text-slate-600 dark:text-slate-400 mb-4">
                    <div class="flex justify-between"><span>Konto-Gebühr:</span> <strong class="text-slate-900 dark:text-white">${b.fee}</strong></div>
                    <div class="flex justify-between"><span>Kundenfreundlichkeit:</span> <strong class="text-emerald-600 dark:text-emerald-400">${b.friendliness}</strong></div>
                </div>
            </div>
            <div class="flex gap-2">
                ${b.tags.map(t => `<span class="text-[10px] bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 px-2 py-0.5 rounded-full font-medium">${t}</span>`).join('')}
            </div>
        </div>
    `).join('');
}

function filterBanks() {
    const query = document.getElementById('bankSearchInput').value;
    renderBanks(query);
}

// Abonnements rendern
function renderSubscriptions() {
    const list = document.getElementById('subscriptionsList');
    list.innerHTML = subscriptions.map(s => `
        <div class="p-3 bg-slate-50 dark:bg-slate-800/60 border border-slate-100 dark:border-slate-700/80 rounded-xl flex items-center justify-between">
            <div>
                <h4 class="font-semibold text-slate-900 dark:text-white text-xs">${s.name}</h4>
                <p class="text-[10px] text-slate-400">Verlängerung: ${s.renewDate}</p>
            </div>
            <div class="text-right">
                <span class="text-xs font-bold text-slate-700 dark:text-slate-200">${s.amount}</span>
                <span class="block text-[10px] text-emerald-600 dark:text-emerald-400 font-medium">${s.status}</span>
            </div>
        </div>
    `).join('');
}

// Modal Hilfsfunktionen & Aktionen
function openModal(id) {
    document.getElementById(id).classList.remove('hidden');
    document.getElementById(id).classList.add('flex');
}

function closeModal(id) {
    document.getElementById(id).classList.add('hidden');
    document.getElementById(id).classList.remove('flex');
}

function handleAddTransaction(event) {
    event.preventDefault();
    const name = document.getElementById('txName').value;
    const amount = parseFloat(document.getElementById('txAmount').value);
    const type = document.getElementById('txType').value;
    const account = document.getElementById('txAccount').value;
    const isFixed = document.getElementById('txIsFixed').value === 'true';

    transactions.unshift({
        id: Date.now(),
        name,
        amount,
        type,
        date: new Date().toLocaleDateString('de-DE'),
        account,
        isFixed
    });

    updateDashboard();
    closeModal('addTransactionModal');
    document.getElementById('transactionForm').reset();
}

function runSimulation() {
    const exp = parseFloat(document.getElementById('simExpense').value) || 0;
    const mExp = parseFloat(document.getElementById('simMonthlyExpense').value) || 0;
    const resultBox = document.getElementById('simResult');

    const newBuffer = currentSavings - exp;
    resultBox.classList.remove('hidden');

    if (newBuffer < 0) {
        resultBox.innerHTML = `⚠️ <strong>Achtung:</strong> Die Sonderausgabe würde deinen Notgroschen um ${formatEuro(Math.abs(newBuffer))} übersteigen!`;
    } else {
        resultBox.innerHTML = `✅ <strong>Szenario tragbar:</strong> Dein Rest-Notgroschen beträgt danach noch ${formatEuro(newBuffer)}. Zusatzkosten belasten dein monatliches Budget mit ${formatEuro(mExp)}.`;
    }
}

function formatEuro(val) {
    return new Intl.NumberFormat('de-DE', { style: 'currency', currency: 'EUR' }).format(val);
}