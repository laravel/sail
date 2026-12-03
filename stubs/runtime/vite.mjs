import { createServer } from 'vite';

// Keep the application's Vite config and plugins; only override container networking.
const server = await createServer({
    server: {
        host: '0.0.0.0',
        port: 5173,
        strictPort: true,
        hmr: { host: 'localhost', clientPort: Number(process.env.VITE_PORT || 5173) },
    },
});
await server.listen();
server.printUrls();
