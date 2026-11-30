// Small UI helpers.
export const $ = (selector, root = document) => root.querySelector(selector);

// html`` escapes every inserted value, so user text can never run as code.
class Safe { constructor(s) { this.s = s; } toString() { return this.s; } }
const escape = (v) => String(v ?? '').replace(/[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const render = (v) => (Array.isArray(v) ? v.map(render).join('') : v instanceof Safe ? v.s : escape(v));
export const html = (parts, ...values) =>
    new Safe(parts.reduce((out, part, i) => out + part + (i < values.length ? render(values[i]) : ''), ''));
export const setHTML = (el, content) => { el.innerHTML = String(content); };

let timer;
export function toast(message, type = 'success') {
    const el = $('#toast');
    el.textContent = message;
    el.className = `toast ${type}`;
    el.hidden = false;
    clearTimeout(timer);
    timer = setTimeout(() => { el.hidden = true; }, 4500);
}

export const formData = (form) => Object.fromEntries(new FormData(form));

export function field(label, name, { type = 'text', value = '', required = true, attrs = '' } = {}) {
    return html`<label>${label}<input name="${name}" type="${type}" value="${value}"
        ${new Safe(`${required ? 'required' : ''} ${attrs}`)}></label>`;
}

export function select(label, name, options, selected) {
    return html`<label>${label}<select name="${name}">${options.map((o) => {
        const [value, text] = Array.isArray(o) ? o : [o, o];
        return html`<option value="${value}" ${value === selected ? 'selected' : ''}>${text}</option>`;
    })}</select></label>`;
}

// A popup form. The dialog stays open if the server reports an error.
export function openForm(title, fields, submitLabel, onSubmit) {
    const dialog = $('#dialog');
    setHTML(dialog, html`<h2>${title}</h2><form>${fields}
        <div class="actions"><button type="submit">${submitLabel}</button>
        <button type="button" class="grey" data-close>Close</button></div>
        <p class="muted" data-error role="alert"></p></form>`);
    $('[data-close]', dialog).onclick = () => dialog.close();
    $('form', dialog).onsubmit = async (event) => {
        event.preventDefault();
        const button = $('button[type=submit]', dialog);
        button.disabled = true;
        try {
            await onSubmit(formData(event.target));
            dialog.close();
        } catch (err) {
            $('[data-error]', dialog).textContent = `⚠️ ${err.message}`;
        } finally {
            button.disabled = false;
        }
    };
    dialog.showModal();
}

export const empty = (message) => html`<div class="empty">${message}</div>`;
export const badge = (status, label = status) => html`<span class="badge ${status}">${label}</span>`;
