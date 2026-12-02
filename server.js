// server.js - Mẫu Express phục vụ giao diện dashboard + API trạng thái.
// Nếu app của Ánh đã có server riêng, chỉ cần copy 2 route (/health, /api/status)
// và dòng express.static vào file chính của app.
const express = require('express');
const os = require('os');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 8000;
app.disable('x-powered-by');

// Health check cho Docker, Nginx, deploy.sh và bot Telegram
app.get('/health', (req, res) => res.json({ status: 'ok' }));

// Thông tin hiển thị trên dashboard (không trả biến môi trường hay secret)
app.get('/api/status', (req, res) => {
  const total = os.totalmem();
  const used = total - os.freemem();
  res.json({
    status: 'ok',
    hostname: os.hostname(),
    node: process.version,
    version: process.env.APP_VERSION || 'dev',
    env: process.env.NODE_ENV || 'development',
    uptime: Math.round(process.uptime()),
    memory: { used, total },
    load: os.loadavg(),
    time: new Date().toISOString(),
  });
});

app.use(express.static(path.join(__dirname, 'public')));

app.listen(PORT, '0.0.0.0', () => console.log(`Server chạy tại cổng ${PORT}`));
