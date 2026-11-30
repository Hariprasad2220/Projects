// App controller: navigation and user actions.
import { api, download, getToken, setToken } from './api.js';
import { $, html, setHTML, toast, field, select, openForm, formData } from './ui.js';
import { store, views, tabs, titles, authView, inventoryRows } from './views.js';

let current = 'dashboard';
let visit = 0;

async function show(tab = current) {
    current = tab;
    const mine = ++visit; // ignore slow responses from a screen the user already left
    try {
        const content = await views[tab]();
        const { unread } = await api('/notifications');
        if (mine !== visit || !store.user) return;
        setHTML($('#view'), content);
        setHTML($('#nav'), html`${tabs[store.user.role].map((t) => html`
            <button class="${t === current ? 'active' : ''}" data-action="tab" data-kind="${t}">
            ${titles[t]}${t === 'alerts' && unread ? ` (${unread})` : ''}</button>`)}`);
    } catch (err) {
        toast(err.message, 'error');
    }
}

function signedIn(user) {
    store.user = user;
    store.filters = { search: '', category: '', status: '' };
    $('#nav').hidden = $('#userbar').hidden = false;
    setHTML($('#userbar'), html`<span>Signed in as <b>${user.name}</b> (${user.role})</span>
        <span class="actions"><button data-action="theme">🌓 Theme</button>
        <button data-action="logout">Log out</button></span>`);
    show('dashboard');
}

function signedOut() {
    store.user = null;
    visit++;
    $('#dialog').close();
    $('#nav').hidden = $('#userbar').hidden = true;
    setHTML($('#view'), authView('login'));
}

function today() { // local date, not UTC
    const d = new Date();
    return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function foodForm(item) {
    const m = store.meta;
    openForm(item ? 'Edit food item' : 'Add food item', [
        field('Food name', 'name', { value: item?.name }),
        select('Category', 'category', m.categories, item?.category),
        field('Quantity', 'quantity', { type: 'number', value: item?.quantity || '', attrs: 'min="0.01" step="0.01"' }),
        select('Unit', 'unit', m.units, item?.unit),
        field('Expiry date', 'expiry_date', { type: 'date', value: item?.expiry_date, attrs: item ? '' : `min="${today()}"` }),
        field('Pickup location', 'pickup_location', { value: item?.pickup_location ?? store.user.address }),
        field('Notes (storage, allergens, pickup time)', 'notes', { value: item?.notes, required: false }),
    ], 'Save', async (data) => {
        await api(item ? `/food/${item.id}` : '/food', item ? 'PUT' : 'POST', data);
        toast('Food item saved.');
        show();
    });
}

const findItem = (id) => store.items.find((i) => i.id === Number(id));

const actions = {
    tab: ({ kind }) => { store.filters = { search: '', category: '', status: '' }; show(kind); },
    'auth-switch': ({ mode }) => setHTML($('#view'), authView(mode)),
    logout: () => { setToken(null); signedOut(); },
    theme: () => localStorage.setItem('fw_dark', document.body.classList.toggle('dark') ? '1' : ''),
    export: () => download('/export/inventory.csv', 'inventory.csv'),
    'add-food': () => foodForm(),
    'edit-food': ({ id }) => foodForm(findItem(id)),
    consume: ({ id, kind }) => {
        const item = findItem(id);
        openForm(`Mark ${item.name} as ${kind}`, field(`Quantity (${item.unit}, max ${item.quantity})`, 'quantity',
            { type: 'number', value: item.quantity, attrs: `min="0.01" max="${item.quantity}" step="0.01"` }),
        'Record', async (data) => {
            const res = await api(`/food/${id}/consume`, 'POST', { ...data, action: kind });
            toast(res.message);
            show();
        });
    },
    'delete-food': async ({ id }) => {
        if (!confirm('Delete this entry? Use this only for mistakes. It is not counted in reports.')) return;
        await api(`/food/${id}`, 'DELETE');
        toast('Item deleted.');
        show();
    },
    request: ({ id }) => {
        const item = findItem(id);
        openForm(`Request ${item.name}`, [
            field(`Quantity (${item.unit}, max ${item.quantity})`, 'quantity',
                { type: 'number', value: item.quantity, attrs: `min="0.01" max="${item.quantity}" step="0.01"` }),
            field('Message to donor (optional)', 'message', { required: false }),
            html`<p class="muted">If approved, the donor will see your phone number.</p><br>`,
        ], 'Send request', async (data) => {
            await api('/requests', 'POST', { ...data, food_id: item.id });
            toast('Request sent to the donor.');
            show();
        });
    },
    'request-act': async ({ id, kind }) => {
        if (kind !== 'approve' && !confirm(`Do you want to ${kind} this request?`)) return;
        const res = await api(`/requests/${id}/${kind}`, 'POST');
        toast(`Request ${res.request.status}.`);
        show();
    },
    rate: ({ id }) => openForm('Rate this donor',
        select('Rating', 'rating', [['5', '5 - Excellent'], ['4', '4 - Good'], ['3', '3 - Okay'], ['2', '2 - Poor'], ['1', '1 - Bad']]),
        'Submit', async (data) => {
            await api(`/requests/${id}/rate`, 'POST', { rating: Number(data.rating) });
            toast('Thanks for your rating.');
            show();
        }),
    'toggle-user': async ({ id, kind }) => {
        if (!confirm(`Do you want to ${kind} this user?`)) return;
        await api(`/admin/users/${id}`, 'PUT', { is_active: kind === 'unblock' });
        show();
    },
};

const forms = {
    login: async (data) => { const r = await api('/auth/login', 'POST', data); setToken(r.token); signedIn(r.user); },
    register: async (data) => { const r = await api('/auth/register', 'POST', data); setToken(r.token); signedIn(r.user); },
    search: async (data) => { Object.assign(store.filters, data); await show(); },
    profile: async (data) => { store.user = (await api('/auth/profile', 'PUT', data)).user; toast('Profile saved.'); signedIn(store.user); },
    password: async (data) => { await api('/auth/password', 'PUT', data); toast('Password changed.'); await show(); },
};

document.addEventListener('click', async (event) => {
    const button = event.target.closest('[data-action]');
    if (!button) return;
    try { await actions[button.dataset.action](button.dataset); }
    catch (err) { toast(err.message, 'error'); }
});

document.addEventListener('submit', async (event) => {
    const name = event.target.dataset.form;
    if (!name) return;
    event.preventDefault();
    try { await forms[name](formData(event.target)); }
    catch (err) { toast(err.message, 'error'); }
});

// Instant filtering on the inventory screen (only the list is redrawn).
document.addEventListener('input', (event) => {
    if (!event.target.closest('[data-filter=inventory]')) return;
    store.filters[event.target.name] = event.target.value;
    setHTML($('#rows'), html`${inventoryRows()}`);
});

window.addEventListener('logged-out', () => { signedOut(); toast('Please log in again.', 'error'); });

// Refresh the dashboard, requests and alerts every minute.
setInterval(() => {
    if (store.user && !$('#dialog').open && ['dashboard', 'requests'].includes(current)) show();
}, 60000);

async function start() {
    if (localStorage.getItem('fw_dark')) document.body.classList.add('dark');
    try {
        store.meta = await api('/meta');
        if (!getToken()) return signedOut();
        signedIn((await api('/auth/me')).user);
    } catch (err) {
        signedOut();
        toast(err.message, 'error');
    }
}
start();
