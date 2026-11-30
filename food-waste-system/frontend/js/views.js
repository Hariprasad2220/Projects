// One function per screen. Each returns HTML; button clicks are handled in app.js.
import { api } from './api.js';
import { html, field, select, empty, badge } from './ui.js';

export const store = { user: null, meta: null, items: [], filters: { search: '', category: '' } };

const statusLabel = (i) => ({
    expired: 'Expired', today: 'Expires today', finished: 'Finished',
    expiring: `Expires in ${i.days_left} day(s)`, fresh: `Good for ${i.days_left} days`,
}[i.status]);

export const authView = (mode = 'login') => html`
<section class="card narrow">
    <h2>${mode === 'login' ? '🔐 Log in' : '📝 Create account'}</h2>
    <form data-form="${mode}">
        ${mode === 'register' ? [
            field('Name or organisation', 'name'),
            select('I am a', 'role', [['donor', 'Donor (I have food)'], ['receiver', 'Receiver (I need food)']]),
            field('Phone number', 'phone', { type: 'tel' }),
            field('Address (optional)', 'address', { required: false }),
        ] : ''}
        ${field('Email', 'email', { type: 'email' })}
        ${field('Password', 'password', { type: 'password', attrs: mode === 'register' ? 'minlength="8"' : '' })}
        <div class="actions">
            <button type="submit">${mode === 'login' ? 'Log in' : 'Register'}</button>
            <button type="button" class="grey" data-action="auth-switch" data-mode="${mode === 'login' ? 'register' : 'login'}">
                ${mode === 'login' ? 'New here? Register' : 'I have an account'}</button>
        </div>
    </form>
</section>`;

const stat = (value, label) => html`<div class="stat"><b>${value}</b><span>${label}</span></div>`;

async function dashboard() {
    const d = await api('/dashboard');
    if (d.role === 'receiver') {
        return html`<div class="grid stats">
            ${stat(d.requests.pending || 0, 'Pending requests')}
            ${stat(d.requests.approved || 0, 'Ready for pickup')}
            ${stat(d.requests.completed || 0, 'Pickups completed')}</div>
        <section class="card"><h2>🤝 Food received</h2>
            ${d.received.length ? d.received.map((r) => html`<div class="row"><div>${r.total} ${r.unit}</div></div>`)
                : empty('No completed pickups yet. Open "Find Food" to request some.')}</section>`;
    }
    const max = Math.max(1, ...d.categories.map((c) => c.total));
    const outcome = (action, title) => {
        const rows = d.outcomes.filter((o) => o.action === action);
        return html`<div class="row"><div><b>${title}</b><div class="muted">
            ${rows.length ? rows.map((o) => `${o.total} ${o.unit}`).join(' • ') : 'Nothing recorded yet'}</div></div></div>`;
    };
    const rescued = (d.events.donated || 0) + (d.events.used || 0);
    const total = rescued + (d.events.wasted || 0);
    return html`<div class="grid stats">
        ${stat(d.stats.items, 'Items in stock')}${stat(d.stats.expiring, 'Expiring within 2 days')}
        ${stat(d.stats.expired, 'Expired')}${stat(d.stats.pending, 'Pending requests')}</div>
    <section class="card"><h2>💡 Smart recommendations</h2>
        ${d.recommendations.map((t) => html`<div class="tip ${t.level}">${t.text}</div>`)}</section>
    <section class="card"><h2>🌱 Impact report</h2>
        ${outcome('donated', '🤝 Donated')}${outcome('used', '🍽️ Used')}${outcome('wasted', '🗑️ Wasted')}
        <p class="muted">${total ? `${Math.round((100 * rescued) / total)}% of recorded entries were donated or used (counted per entry, not by weight).`
            : 'Your rescue rate appears after you record food as donated, used or wasted.'}</p></section>
    <section class="card"><h2>📊 Stock by category (number of items)</h2>
        ${d.categories.length ? d.categories.map((c) => html`<div class="bar"><span>${c.category}</span>
            <div class="track"><div class="fill" style="width:${(100 * c.total) / max}%"></div></div><b>${c.total}</b></div>`)
            : empty('No stock yet.')}</section>`;
}

export function inventoryRows() {
    const { search, category, status } = store.filters;
    const rows = store.items.filter((i) =>
        i.name.toLowerCase().includes((search || '').toLowerCase())
        && (!category || i.category === category) && (!status || i.status === status));
    if (!rows.length) return empty('No matching food items.');
    return rows.map((i) => html`<div class="row"><div>
            <b>${i.name}</b>${badge(i.status, statusLabel(i))}
            <div class="muted">📦 ${i.quantity} ${i.unit} • 🏷️ ${i.category} • Exp: ${i.expiry_date} • 📍 ${i.pickup_location}
            ${store.user.role === 'admin' ? ` • 👤 ${i.donor_name}` : ''}</div>
            ${i.notes ? html`<div class="muted">📝 ${i.notes}</div>` : ''}</div>
        <div class="actions">
            ${i.quantity > 0 && i.status !== 'expired' ? html`<button class="green" data-action="consume" data-kind="used" data-id="${i.id}">Used</button>` : ''}
            ${i.quantity > 0 ? html`<button class="grey" data-action="consume" data-kind="wasted" data-id="${i.id}">Wasted</button>` : ''}
            <button data-action="edit-food" data-id="${i.id}">Edit</button>
            <button class="red" data-action="delete-food" data-id="${i.id}">Delete</button>
        </div></div>`);
}

async function inventory() {
    store.items = (await api('/food/mine')).items;
    return html`<section class="card"><h2>📋 Food inventory</h2>
        <div class="actions">
            ${store.user.role === 'donor' ? html`<button data-action="add-food">➕ Add food</button>` : ''}
            <button class="grey" data-action="export">⬇️ Export CSV</button></div><br>
        <div class="filters" data-filter="inventory">
            ${field('Search by name', 'search', { value: store.filters.search, required: false })}
            ${select('Category', 'category', [['', 'All categories'], ...store.meta.categories], store.filters.category)}
            ${select('Status', 'status', [['', 'All statuses'], ['expired', 'Expired'], ['today', 'Expires today'],
                ['expiring', 'Expiring soon'], ['fresh', 'Fresh'], ['finished', 'Finished']], store.filters.status)}
        </div><div id="rows">${inventoryRows()}</div></section>`;
}

async function market() {
    const query = new URLSearchParams({ search: store.filters.search || '', category: store.filters.category || '' });
    store.items = (await api(`/food/available?${query}`)).items;
    return html`<section class="card"><h2>🔎 Find available food</h2>
        <form class="filters" data-form="search">
            ${field('Food name or location', 'search', { value: store.filters.search, required: false })}
            ${select('Category', 'category', [['', 'All categories'], ...store.meta.categories], store.filters.category)}
            <button type="submit">Search</button></form>
        ${store.items.length ? store.items.map((i) => html`<div class="row"><div>
            <b>${i.name}</b>${badge(i.status, statusLabel(i))}
            <div class="muted">📦 ${i.quantity} ${i.unit} • 🏷️ ${i.category} • Exp: ${i.expiry_date}</div>
            <div class="muted">📍 ${i.pickup_location} • 👤 ${i.donor_name} ${i.donor_rating ? `• ⭐ ${i.donor_rating}` : ''}</div>
            ${i.notes ? html`<div class="muted">📝 ${i.notes}</div>` : ''}</div>
            <div class="actions"><button class="green" data-action="request" data-id="${i.id}">Request food</button></div></div>`)
            : empty('No food is available for this search.')}
        <p class="muted">🔒 The donor's phone number appears under "Requests" after the donor approves.
        Always check food quality and safety at pickup.</p></section>`;
}

async function requests() {
    const list = (await api('/requests')).requests;
    const { role, id } = store.user;
    const button = (r, action, label, cls) =>
        html`<button class="${cls}" data-action="request-act" data-kind="${action}" data-id="${r.id}">${label}</button>`;
    return html`<section class="card"><h2>📨 Donation requests</h2>
        ${list.length ? list.map((r) => {
            const manages = role === 'admin' || r.donor_id === id;
            return html`<div class="row"><div>
            <b>${r.food_name} — ${r.quantity} ${r.unit}</b>${badge(r.status)}
            <div class="muted">🍽️ ${r.donor_name} ${r.donor_phone ? html`• 📞 <a href="tel:${r.donor_phone}">${r.donor_phone}</a>` : ''}</div>
            <div class="muted">🤝 ${r.receiver_name} ${r.receiver_phone ? html`• 📞 <a href="tel:${r.receiver_phone}">${r.receiver_phone}</a>` : ''}</div>
            <div class="muted">📍 ${r.pickup_location} • Exp: ${r.expiry_date}</div>
            ${r.message ? html`<div class="muted">💬 ${r.message}</div>` : ''}
            ${r.rating ? html`<div class="muted">Rating: ${'⭐'.repeat(r.rating)}</div>` : ''}</div>
            <div class="actions">
                ${r.status === 'pending' && manages ? [button(r, 'approve', 'Approve', 'green'), button(r, 'reject', 'Reject', 'red')] : ''}
                ${r.status === 'approved' && manages ? button(r, 'complete', 'Confirm pickup', 'green') : ''}
                ${(r.status === 'pending' && (role !== 'donor')) || r.status === 'approved' ? button(r, 'cancel', 'Cancel', 'grey') : ''}
                ${r.status === 'completed' && role === 'receiver' && !r.rating
                    ? html`<button data-action="rate" data-id="${r.id}">⭐ Rate donor</button>` : ''}
            </div></div>`;
        }) : empty('No requests yet.')}</section>`;
}

async function alerts() {
    const data = await api('/notifications');
    const page = html`<section class="card"><h2>🔔 Notifications</h2>
        ${data.notifications.length ? data.notifications.map((n) => html`<div class="tip ${n.is_read ? 'success' : 'info'}">
            ${n.is_read ? '' : '🆕 '}${n.message}<div class="muted">${new Date(`${n.created_at.replace(' ', 'T')}Z`).toLocaleString()}</div></div>`)
            : empty('No notifications yet.')}</section>`;
    if (data.unread) await api('/notifications/read', 'POST');
    return page;
}

async function profile() {
    const u = store.user;
    return html`<section class="card narrow"><h2>👤 My profile</h2>
        <p class="muted">${u.email} • ${u.role}</p><br>
        <form data-form="profile">${field('Name', 'name', { value: u.name })}
            ${field('Phone number', 'phone', { type: 'tel', value: u.phone })}
            ${field('Address', 'address', { value: u.address, required: false })}
            <button type="submit">Save profile</button></form></section>
    <section class="card narrow"><h2>🔑 Change password</h2>
        <form data-form="password">${field('Current password', 'current_password', { type: 'password' })}
            ${field('New password', 'new_password', { type: 'password', attrs: 'minlength="8"' })}
            <button type="submit">Change password</button></form></section>`;
}

async function users() {
    const list = (await api('/admin/users')).users;
    return html`<section class="card"><h2>🛡️ Manage users</h2><div class="table-wrap"><table>
        <tr><th>Name</th><th>Email</th><th>Phone</th><th>Role</th><th>Status</th><th></th></tr>
        ${list.map((u) => html`<tr><td>${u.name}</td><td>${u.email}</td><td>${u.phone}</td><td>${u.role}</td>
            <td>${u.is_active ? 'Active' : 'Blocked'}</td><td>${u.id === store.user.id ? ''
                : html`<button class="${u.is_active ? 'red' : 'green'}" data-action="toggle-user" data-id="${u.id}"
                    data-kind="${u.is_active ? 'block' : 'unblock'}">${u.is_active ? 'Block' : 'Unblock'}</button>`}</td></tr>`)}
        </table></div></section>`;
}

export const views = { dashboard, inventory, market, requests, alerts, profile, users };
export const tabs = {
    donor: ['dashboard', 'inventory', 'requests', 'alerts', 'profile'],
    receiver: ['dashboard', 'market', 'requests', 'alerts', 'profile'],
    admin: ['dashboard', 'inventory', 'market', 'requests', 'users', 'alerts', 'profile'],
};
export const titles = {
    dashboard: '🏠 Dashboard', inventory: '📦 Inventory', market: '🔎 Find Food', requests: '📨 Requests',
    alerts: '🔔 Alerts', profile: '👤 Profile', users: '🛡️ Users',
};
