// Run in a disposable, running Rust or Go starter to exercise the published HMR socket.
import assert from 'node:assert/strict';
import { utimes } from 'node:fs/promises';
import { once } from 'node:events';

const origin = `http://localhost:${process.env.APP_PORT}`;
const vite = `http://localhost:${process.env.VITE_PORT}`;
const css = '/resources/css/app.css';
const client = await fetch(`${vite}/@vite/client`, { headers: { Origin: origin } });
assert.equal(client.headers.get('access-control-allow-origin'), origin);
const token = (await client.text()).match(/const wsToken = "([^"]+)"/)?.[1];
assert.ok(token, 'Vite client did not advertise a WebSocket token');
assert.equal((await fetch(`${vite}${css}?import`)).status, 200);

const socket = new WebSocket(`${vite.replace('http:', 'ws:')}/?token=${token}`, 'vite-hmr');
const timeout = setTimeout(() => { throw new Error('No CSS update received via HMR'); }, 15000);
try {
    for (;;) {
        const [event] = await once(socket, 'message');
        const message = JSON.parse(event.data);
        if (message.type === 'connected') {
            const now = new Date();
            await utimes(`.${css}`, now, now);
        } else if (message.type === 'update' && message.updates.some(update => update.path.split('?')[0] === css)) {
            console.log('CSS update received through the published Vite WebSocket.');
            break;
        }
    }
} finally {
    clearTimeout(timeout);
    socket.close();
}
