// All communication with the Flask backend.
const KEY = 'fw_token';
export const getToken = () => localStorage.getItem(KEY);
export const setToken = (t) => (t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY));

export async function api(path, method = 'GET', data) {
    const headers = {};
    if (getToken()) headers.Authorization = `Bearer ${getToken()}`;
    if (data) headers['Content-Type'] = 'application/json';
    let res;
    try {
        res = await fetch(`/api${path}`, { method, headers, body: data && JSON.stringify(data) });
    } catch {
        throw new Error('Cannot reach the server. Is "python run.py" still running?');
    }
    const json = await res.json().catch(() => ({}));
    if (!res.ok) {
        if (res.status === 401 && getToken() && path !== '/auth/login') {
            setToken(null);
            window.dispatchEvent(new Event('logged-out'));
        }
        throw new Error(json.error || 'Something went wrong.');
    }
    return json;
}

export async function download(path, filename) {
    const res = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${getToken()}` } });
    if (!res.ok) throw new Error('Download failed.');
    const url = URL.createObjectURL(await res.blob());
    const link = Object.assign(document.createElement('a'), { href: url, download: filename });
    link.click();
    URL.revokeObjectURL(url);
}
