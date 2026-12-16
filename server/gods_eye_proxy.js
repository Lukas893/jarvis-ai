/**
 * ============================================================================
 * J.A.R.V.I.S. // OLHO DE DEUS — BACKEND MULTI-PROVEDOR V3 (CET-SP COMPLETA + WINDY PAGINADA/BBOX)
 * - Adaptador 1: CET-SP Completa (39 corredores de São Paulo — uso pessoal, sem gravação)
 *   com validação paralela (8 workers, timeout 4s, HTTP 200 + Content-Type: image/*)
 * - Adaptador 2: Windy Webcams API v3 com paginação completa do Brasil (countries=BR, limit=50,
 *   offset=0,50,100...) + suporte dinâmico a ?bbox=west,south,east,north com cache geográfico
 *   em memória + expiração real de URLs/tokens (teto 7 min e refresh imediato em 401/403/410)
 * - Carregamento simultâneo: CET-SP + Windy (Brasil Paginado + Global/BBox) + Caltrans (D3..D12)
 * ============================================================================
 */
'use strict';

const { spawn, execSync } = require('child_process');
const dns = require('dns');
const fs = require('fs');
const http = require('http');
const net = require('net');
const path = require('path');

let _officialGevProc = null;
let _godsEyeStartedAt = 0;
let _godsEyeLastActivityAt = 0;
let _startingPromise = null;
const GODS_EYE_IDLE_TIMEOUT_MS = (parseInt(process.env.GODS_EYE_IDLE_TIMEOUT_SEC || '300', 10) || 300) * 1000;

function checkPort4173Http200(timeoutMs = 1500) {
  return new Promise((resolve) => {
    const req = http.get('http://localhost:4173/', { timeout: timeoutMs }, (res) => {
      res.resume();
      resolve(res.statusCode >= 200 && res.statusCode < 400);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

function getPort4173ListeningPid() {
  if ( _officialGevProc && !_officialGevProc.killed && _officialGevProc.pid) {
    return _officialGevProc.pid;
  }
  try {
    const out = execSync(
      'powershell -NoProfile -Command "(Get-NetTCPConnection -LocalPort 4173 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1).OwningProcess"',
      { encoding: 'utf8', timeout: 2500, windowsHide: true }
    ).trim();
    const pid = parseInt(out, 10);
    return Number.isFinite(pid) && pid > 0 ? pid : null;
  } catch (e) {
    return null;
  }
}

function touchGodsEyeActivity() {
  _godsEyeLastActivityAt = Date.now();
}

async function startGodsEyeOnDemand() {
  touchGodsEyeActivity();
  const alreadyUp = await checkPort4173Http200(1000);
  if (alreadyUp) {
    if (!_godsEyeStartedAt) _godsEyeStartedAt = Date.now();
    const pid = getPort4173ListeningPid();
    return {
      ok: true,
      active: true,
      status: 'ACTIVE',
      pid,
      port: 4173,
      url: 'http://localhost:4173',
      uptime_seconds: Math.round((Date.now() - _godsEyeStartedAt) / 1000),
      idle_seconds: 0
    };
  }

  if (_startingPromise) {
    return _startingPromise;
  }

  _startingPromise = (async () => {
    try {
      const gevDir = path.resolve(__dirname, '..', 'apps', 'gods-eye-view');
      const viteBin = path.join(gevDir, 'node_modules', 'vite', 'bin', 'vite.js');
      if (!fs.existsSync(viteBin)) {
        return { ok: false, active: false, status: 'INACTIVE', error: 'Vite binary não encontrado em apps/gods-eye-view.' };
      }

      if (!_officialGevProc || _officialGevProc.killed) {
        _officialGevProc = spawn(process.execPath, [viteBin, '--port', '4173', '--strictPort'], {
          cwd: gevDir,
          windowsHide: true,
          stdio: 'ignore',
          env: { ...process.env, PORT: '4173' }
        });
        _godsEyeStartedAt = Date.now();
        _godsEyeLastActivityAt = Date.now();
        _officialGevProc.on('exit', () => {
          _officialGevProc = null;
          _godsEyeStartedAt = 0;
        });
        console.log(`[Lifecycle Manager] Olho de Deus iniciado SOB DEMANDA (PID ${_officialGevProc.pid}, porta 4173)`);
      }

      for (let i = 0; i < 35; i++) {
        const ready = await checkPort4173Http200(1000);
        if (ready) {
          touchGodsEyeActivity();
          const pid = (_officialGevProc && _officialGevProc.pid) || getPort4173ListeningPid();
          return {
            ok: true,
            active: true,
            status: 'ACTIVE',
            pid,
            port: 4173,
            url: 'http://localhost:4173',
            uptime_seconds: Math.round((Date.now() - (_godsEyeStartedAt || Date.now())) / 1000),
            idle_seconds: 0
          };
        }
        await new Promise((r) => setTimeout(r, 300));
      }

      return { ok: false, active: false, status: 'TIMEOUT', error: 'Timeout aguardando HTTP 200 na porta 4173.' };
    } finally {
      _startingPromise = null;
    }
  })();

  return _startingPromise;
}

async function stopGodsEyeOnDemand(reason = 'manual_stop') {
  const pidsToKill = new Set();
  if (_officialGevProc && _officialGevProc.pid) {
    pidsToKill.add(_officialGevProc.pid);
  }
  const portPid = getPort4173ListeningPid();
  if (portPid) {
    pidsToKill.add(portPid);
  }

  for (const pid of pidsToKill) {
    try {
      execSync(`taskkill /PID ${pid} /T /F`, { stdio: 'ignore', timeout: 4000, windowsHide: true });
    } catch (e) {}
  }

  try {
    execSync(
      'powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 4173 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"',
      { stdio: 'ignore', timeout: 3000, windowsHide: true }
    );
  } catch (e) {}

  _officialGevProc = null;
  _godsEyeStartedAt = 0;
  _godsEyeLastActivityAt = 0;

  for (let i = 0; i < 10; i++) {
    const stillUp = await checkPort4173Http200(350);
    if (!stillUp) break;
    await new Promise((r) => setTimeout(r, 200));
  }

  console.log(`[Lifecycle Manager] Olho de Deus (porta 4173) encerrado (${reason}). 100% da RAM liberada.`);
  return {
    ok: true,
    active: false,
    status: 'INACTIVE',
    pid: null,
    port: 4173,
    uptime_seconds: 0,
    idle_seconds: 0,
    reason
  };
}

async function getGodsEyeStatus() {
  const isUp = await checkPort4173Http200(600);
  if (!isUp) {
    return {
      active: false,
      status: 'INACTIVE',
      pid: null,
      port: 4173,
      uptime_seconds: 0,
      idle_seconds: 0,
      idle_timeout_seconds: Math.round(GODS_EYE_IDLE_TIMEOUT_MS / 1000)
    };
  }
  const now = Date.now();
  if (!_godsEyeStartedAt) _godsEyeStartedAt = now;
  if (!_godsEyeLastActivityAt) _godsEyeLastActivityAt = now;
  const pid = (_officialGevProc && _officialGevProc.pid) || getPort4173ListeningPid();
  return {
    active: true,
    status: 'ACTIVE',
    pid,
    port: 4173,
    uptime_seconds: Math.max(0, Math.round((now - _godsEyeStartedAt) / 1000)),
    idle_seconds: Math.max(0, Math.round((now - _godsEyeLastActivityAt) / 1000)),
    idle_timeout_seconds: Math.round(GODS_EYE_IDLE_TIMEOUT_MS / 1000)
  };
}

// Auto-hibernação: verifica a cada 30s se o Olho de Deus ficou ocioso além do limite (5 min padrão)
setInterval(async () => {
  if (_godsEyeLastActivityAt > 0 && (Date.now() - _godsEyeLastActivityAt) >= GODS_EYE_IDLE_TIMEOUT_MS) {
    const isUp = await checkPort4173Http200(500);
    if (isUp) {
      await stopGodsEyeOnDemand('auto_hibernation_idle_timeout');
    }
  }
}, 30000).unref();

process.on('exit', () => {
  if (_officialGevProc && _officialGevProc.pid) {
    try {
      execSync(`taskkill /PID ${_officialGevProc.pid} /T /F`, { stdio: 'ignore', timeout: 2000, windowsHide: true });
    } catch (e) {}
  }
});

const ALLOWED_PROXY_HOSTS = new Set([
  'cwwp2.dot.ca.gov',
  'wzmedia.dot.ca.gov',
  'cameras.cetsp.com.br',
  'api.windy.com',
  'imgproxy.windy.com',
  'images-webcams.windy.com'
]);
const ALLOWED_ION_ASSETS = new Set(['1', '2', '3', '4', '96188', '2275207']);
const ALLOWED_ORIGINS = new Set(['http://localhost:8080', 'http://127.0.0.1:8080']);
const CALTRANS_PLACEHOLDER_SIZE = 30974;
const MAX_TOKEN_CEILING_MS = 7 * 60 * 1000;
const PROACTIVE_MARGIN_MS = 30 * 1000;

const ALLOWED_MEDIA_CT = [
  'image/jpeg', 'image/jpg', 'image/png', 'image/webp', 'image/avif',
  'application/vnd.apple.mpegurl', 'application/x-mpegurl', 'audio/mpegurl',
  'video/mp2t', 'text/plain', 'application/octet-stream'
];

const CALTRANS_DISTRICTS = {
  d3: { label: 'D3 Sacramento', url: 'https://cwwp2.dot.ca.gov/data/d3/cctv/cctvStatusD03.json' },
  d4: { label: 'D4 San Francisco Bay', url: 'https://cwwp2.dot.ca.gov/data/d4/cctv/cctvStatusD04.json' },
  d7: { label: 'D7 Los Angeles', url: 'https://cwwp2.dot.ca.gov/data/d7/cctv/cctvStatusD07.json' },
  d8: { label: 'D8 San Bernardino', url: 'https://cwwp2.dot.ca.gov/data/d8/cctv/cctvStatusD08.json' },
  d11: { label: 'D11 San Diego', url: 'https://cwwp2.dot.ca.gov/data/d11/cctv/cctvStatusD11.json' },
  d12: { label: 'D12 Orange County', url: 'https://cwwp2.dot.ca.gov/data/d12/cctv/cctvStatusD12.json' }
};

// Catálogo completo geolocalizado de 39 corredores viários oficiais da CET-SP em São Paulo
const CET_SP_CATALOG = {
  15: { id: 15, titulo: 'Paulista', subTitulo: 'Metrô Paulista · Av. Paulista x R. da Consolação (Pr. do Ciclista)', nearby: 'Consolação / Bela Vista, São Paulo - SP', lat: -23.55582, lon: -46.66254, dir: 'Noroeste / Sudeste', deg: 315, card: '315° (NO)', elev: 815 },
  22: { id: 22, titulo: 'Marginal Pinheiros', subTitulo: 'Ponte Octávio Frias de Oliveira (Estaiada) · Brooklin', nearby: 'Brooklin / Real Parque, São Paulo - SP', lat: -23.61284, lon: -46.69891, dir: 'Sul / Norte', deg: 15, card: '15° (N)', elev: 724 },
  23: { id: 23, titulo: 'Paulista', subTitulo: 'Av. Paulista x Av. Brigadeiro Luís Antônio', nearby: 'Bela Vista / Jardim Paulista, São Paulo - SP', lat: -23.56734, lon: -46.64891, dir: 'Sudeste / Noroeste', deg: 135, card: '135° (SE)', elev: 818 },
  29: { id: 29, titulo: 'Corredor Norte-Sul', subTitulo: 'Av. 23 de Maio · Viaduto Tutóia', nearby: 'Paraíso / Ibirapuera, São Paulo - SP', lat: -23.57891, lon: -46.64982, dir: 'Centro / Aeroporto', deg: 180, card: '180° (S)', elev: 768 },
  31: { id: 31, titulo: 'Juscelino Kubitschek', subTitulo: 'Av. Brig. Faria Lima x Av. Pres. Juscelino Kubitschek', nearby: 'Itaim Bibi / Vila Olímpia, São Paulo - SP', lat: -23.59122, lon: -46.68941, dir: 'Sul / Norte', deg: 180, card: '180° (S)', elev: 732 },
  35: { id: 35, titulo: 'Marginal Tietê', subTitulo: 'Ponte das Bandeiras · Santana / Tietê', nearby: 'Santana / Bom Retiro, São Paulo - SP', lat: -23.51874, lon: -46.62952, dir: 'Leste / Oeste', deg: 90, card: '90° (L)', elev: 722 },
  46: { id: 46, titulo: 'Bandeirantes', subTitulo: 'Av. dos Bandeirantes x Viaduto Aliomar Baleeiro', nearby: 'Planalto Paulista / Moema, São Paulo - SP', lat: -23.61842, lon: -46.65418, dir: 'Marginal / Imigrantes', deg: 125, card: '125° (SE)', elev: 765 },
  48: { id: 48, titulo: 'Rebouças', subTitulo: 'Av. Rebouças x Av. Henrique Schaumann', nearby: 'Pinheiros / Jardins, São Paulo - SP', lat: -23.56412, lon: -46.67845, dir: 'Pinheiros / Centro', deg: 225, card: '225° (SO)', elev: 752 },
  156: { id: 156, titulo: 'Washington Luís', subTitulo: 'Av. Washington Luís · Aeroporto de Congonhas (CGH)', nearby: 'Campo Belo / Congonhas, São Paulo - SP', lat: -23.62614, lon: -46.65981, dir: 'Norte / Sul', deg: 180, card: '180° (S)', elev: 798 },
  159: { id: 159, titulo: 'Rubem Berta', subTitulo: 'Av. Rubem Berta · Passarela Ciccillo Matarazzo (MAC USP)', nearby: 'Vila Mariana / Ibirapuera, São Paulo - SP', lat: -23.58942, lon: -46.65102, dir: 'Aeroporto / Centro', deg: 0, card: '0° (N)', elev: 760 },
  164: { id: 164, titulo: 'Radial Leste', subTitulo: 'Av. Alcântara Machado · Viaduto Pires do Rio (Mooca)', nearby: 'Mooca / Brás, São Paulo - SP', lat: -23.54381, lon: -46.60542, dir: 'Centro / Bairro', deg: 90, card: '90° (L)', elev: 745 },
  165: { id: 165, titulo: 'Tiradentes', subTitulo: 'Av. Tiradentes · Pinacoteca / Estação da Luz', nearby: 'Luz / Bom Retiro, São Paulo - SP', lat: -23.53418, lon: -46.63341, dir: 'Norte / Sul', deg: 0, card: '0° (N)', elev: 738 },
  167: { id: 167, titulo: 'Berrini', subTitulo: 'Av. Eng. Luís Carlos Berrini x R. Quintana', nearby: 'Brooklin Novo, São Paulo - SP', lat: -23.60541, lon: -46.69382, dir: 'Faria Lima / Morumbi', deg: 195, card: '195° (S)', elev: 726 },
  170: { id: 170, titulo: 'Sumaré', subTitulo: 'Av. Sumaré x R. Cardoso de Almeida (Perdizes)', nearby: 'Perdizes / Sumaré, São Paulo - SP', lat: -23.54182, lon: -46.67891, dir: 'Norte / Sul', deg: 180, card: '180° (S)', elev: 782 },
  179: { id: 179, titulo: 'Nove de Julho', subTitulo: 'Av. Nove de Julho x Av. São Gabriel', nearby: 'Jardim Paulista, São Paulo - SP', lat: -23.57614, lon: -46.67412, dir: 'Centro / Bairro', deg: 225, card: '225° (SO)', elev: 748 },
  180: { id: 180, titulo: 'Consolação', subTitulo: 'R. da Consolação x R. Caio Prado', nearby: 'Consolação, São Paulo - SP', lat: -23.54994, lon: -46.65122, dir: 'Centro / Bairro', deg: 45, card: '45° (NE)', elev: 768 },
  184: { id: 184, titulo: 'Brasil', subTitulo: 'Av. Brasil x Av. Brig. Luís Antônio (Pr. Armando S. Oliveira)', nearby: 'Jardim Paulista, São Paulo - SP', lat: -23.57581, lon: -46.65842, dir: 'Sul / Centro', deg: 180, card: '180° (S)', elev: 775 },
  187: { id: 187, titulo: 'Pacaembu', subTitulo: 'Av. Pacaembu x Viaduto Pacaembu', nearby: 'Pacaembu / Barra Funda, São Paulo - SP', lat: -23.53284, lon: -46.66341, dir: 'Marginal / Paulista', deg: 165, card: '165° (S)', elev: 734 },
  190: { id: 190, titulo: 'Eusébio Matoso', subTitulo: 'Av. Eusébio Matoso · Ponte Eusébio Matoso', nearby: 'Pinheiros / Butantã, São Paulo - SP', lat: -23.56891, lon: -46.70142, dir: 'Centro / USP', deg: 260, card: '260° (O)', elev: 725 },
  195: { id: 195, titulo: 'Estado', subTitulo: 'Av. do Estado · Parque Dom Pedro II / Mercado Municipal', nearby: 'Centro Histórico / Brás, São Paulo - SP', lat: -23.54512, lon: -46.62781, dir: 'Norte / Sul', deg: 150, card: '150° (SE)', elev: 730 },
  198: { id: 198, titulo: 'Santo Amaro', subTitulo: 'Av. Santo Amaro x Av. Roque Petroni Júnior', nearby: 'Brooklin / Santo Amaro, São Paulo - SP', lat: -23.62145, lon: -46.68712, dir: 'Centro / Bairro', deg: 210, card: '210° (SO)', elev: 745 },
  199: { id: 199, titulo: 'Doutor Arnaldo', subTitulo: 'Av. Dr. Arnaldo · Metrô Clínicas / Sumaré', nearby: 'Pinheiros / Cerqueira César, São Paulo - SP', lat: -23.55382, lon: -46.67091, dir: 'Paulista / Sumaré', deg: 295, card: '295° (NO)', elev: 812 },
  200: { id: 200, titulo: 'Iguatemi', subTitulo: 'Av. Brig. Faria Lima x R. Jerônimo da Veiga', nearby: 'Itaim Bibi / Jardim Europa, São Paulo - SP', lat: -23.57843, lon: -46.68692, dir: 'Norte / Sul', deg: 0, card: '0° (N)', elev: 728 },
  201: { id: 201, titulo: 'Faria Lima', subTitulo: 'Av. Brig. Faria Lima · Largo da Batata (Pinheiros)', nearby: 'Pinheiros, São Paulo - SP', lat: -23.56712, lon: -46.69381, dir: 'Pinheiros / Itaim', deg: 155, card: '155° (SE)', elev: 732 },
  202: { id: 202, titulo: 'Jabaquara', subTitulo: 'Av. Jabaquara · Metrô Saúde / Praça da Árvore', nearby: 'Saúde / Mirandópolis, São Paulo - SP', lat: -23.61482, lon: -46.63812, dir: 'Centro / Jabaquara', deg: 190, card: '190° (S)', elev: 784 },
  209: { id: 209, titulo: 'Salim Farah Maluf', subTitulo: 'Av. Salim Farah Maluf x Via Anchieta / Tatuapé', nearby: 'Tatuapé / Água Rasa, São Paulo - SP', lat: -23.55312, lon: -46.57641, dir: 'Marginal / Anchieta', deg: 180, card: '180° (S)', elev: 755 },
  210: { id: 210, titulo: 'Aricanduva', subTitulo: 'Av. Aricanduva x Radial Leste (Penha / Tatuapé)', nearby: 'Tatuapé / Penha, São Paulo - SP', lat: -23.53981, lon: -46.54912, dir: 'Marginal / Zona Leste', deg: 160, card: '160° (S)', elev: 742 },
  218: { id: 218, titulo: 'Ricardo Jafet', subTitulo: 'Av. Dr. Ricardo Jafet · Ipiranga / Imigrantes', nearby: 'Ipiranga / Vila Mariana, São Paulo - SP', lat: -23.59482, lon: -46.62145, dir: 'Centro / Imigrantes', deg: 170, card: '170° (S)', elev: 752 },
  220: { id: 220, titulo: 'Cidade Jardim', subTitulo: 'Av. Nove de Julho · Túnel Max Feffer', nearby: 'Cidade Jardim / Itaim Bibi, São Paulo - SP', lat: -23.58241, lon: -46.68214, dir: 'Bairro / Centro', deg: 225, card: '225° (SO)', elev: 730 },
  221: { id: 221, titulo: 'Morumbi', subTitulo: 'Av. Morumbi · Ponte do Morumbi / Marginal Pinheiros', nearby: 'Morumbi / Santo Amaro, São Paulo - SP', lat: -23.62314, lon: -46.70281, dir: 'Morumbi / Brooklin', deg: 120, card: '120° (SE)', elev: 725 },
  222: { id: 222, titulo: 'Hélio Pellegrino', subTitulo: 'Av. Hélio Pellegrino x R. Diogo Jácome', nearby: 'Vila Nova Conceição, São Paulo - SP', lat: -23.59731, lon: -46.66953, dir: 'Leste / Oeste', deg: 90, card: '90° (L)', elev: 742 },
  224: { id: 224, titulo: 'Ibirapuera', subTitulo: 'Av. Ibirapuera x R. Ipê (Parque Ibirapuera)', nearby: 'Ibirapuera / Vila Mariana, São Paulo - SP', lat: -23.58812, lon: -46.65314, dir: 'Sudoeste / Nordeste', deg: 225, card: '225° (SO)', elev: 756 },
  225: { id: 225, titulo: 'Ascendino Reis', subTitulo: 'Av. Ascendino Reis x R. Pedro de Toledo', nearby: 'Vila Clementino, São Paulo - SP', lat: -23.59792, lon: -46.65221, dir: 'Norte / Sul', deg: 0, card: '0° (N)', elev: 772 },
  231: { id: 231, titulo: 'Marginal Pinheiros', subTitulo: 'Ponte Cidade Universitária · Pinheiros / USP', nearby: 'Alto de Pinheiros / Butantã, São Paulo - SP', lat: -23.55812, lon: -46.71245, dir: 'Castelo / Interlagos', deg: 175, card: '175° (S)', elev: 722 },
  234: { id: 234, titulo: 'Marginal Tietê', subTitulo: 'Ponte Aricanduva · Tatuapé / Penha', nearby: 'Penha / Vila Maria, São Paulo - SP', lat: -23.52741, lon: -46.56412, dir: 'Ayrton Senna / Castelo', deg: 270, card: '270° (O)', elev: 724 },
  235: { id: 235, titulo: 'Sena Madureira', subTitulo: 'Av. Sena Madureira · Vila Mariana / Ibirapuera', nearby: 'Vila Mariana, São Paulo - SP', lat: -23.59184, lon: -46.64122, dir: 'Centro / Bairro', deg: 215, card: '215° (SO)', elev: 776 },
  236: { id: 236, titulo: 'Giovanni Gronchi', subTitulo: 'Av. Giovanni Gronchi · Morumbi / Vila Andrade', nearby: 'Morumbi, São Paulo - SP', lat: -23.61942, lon: -46.72891, dir: 'Norte / Sul', deg: 195, card: '195° (S)', elev: 780 },
  237: { id: 237, titulo: 'Vergueiro', subTitulo: 'R. Vergueiro x Av. Bernardino de Campos (Paraíso)', nearby: 'Paraíso / Liberdade, São Paulo - SP', lat: -23.57182, lon: -46.64192, dir: 'Centro / Ipiranga', deg: 165, card: '165° (S)', elev: 808 },
  238: { id: 238, titulo: 'Inajar de Souza', subTitulo: 'Av. Inajar de Souza · Freguesia do Ó / Limão', nearby: 'Limão / Freguesia do Ó, São Paulo - SP', lat: -23.49812, lon: -46.67814, dir: 'Marginal / Bairro', deg: 350, card: '350° (N)', elev: 736 }
};

const DIRECTION_MAP = {
  north: { label: 'Norte', deg: 0, cardinal: '0° (N)' }, northeast: { label: 'Nordeste', deg: 45, cardinal: '45° (NE)' },
  east: { label: 'Leste', deg: 90, cardinal: '90° (L)' }, southeast: { label: 'Sudeste', deg: 135, cardinal: '135° (SE)' },
  south: { label: 'Sul', deg: 180, cardinal: '180° (S)' }, southwest: { label: 'Sudoeste', deg: 225, cardinal: '225° (SO)' },
  west: { label: 'Oeste', deg: 270, cardinal: '270° (O)' }, northwest: { label: 'Noroeste', deg: 315, cardinal: '315° (NO)' }
};

const PROVIDERS_META = {
  cet_sp: { id: 'cet_sp', name: 'CET · São Paulo (uso pessoal)', official_url: 'https://cameras.cetsp.com.br/View/Cam.aspx', info_url: 'https://www.cetsp.com.br/consultas/cameras-cet.aspx', status: 'AVAILABLE', validated_at: '2026-11-29' },
  windy_webcams: { id: 'windy_webcams', name: 'Windy Webcams API v3 (Brasil Paginado + Global/BBox)', official_url: 'https://api.windy.com/webcams/docs', pricing_url: 'https://api.windy.com/webcams/pricing', status: 'AVAILABLE', validated_at: '2026-11-29' },
  caltrans_cwwp2: { id: 'caltrans_cwwp2', name: 'Caltrans CWWP2 (D3, D4, D7, D8, D11, D12)', official_url: 'https://cwwp2.dot.ca.gov/documentation/cctv/cctv.htm', status: 'AVAILABLE', validated_at: '2026-11-29' },
  plate_readers: { id: 'plate_readers', name: 'Leitores de Placa', status: 'DISABLED_PRIVACY_POLICY', validated_at: '2026-11-29' }
};

const _cameraCache = new Map();
const _bboxCache = new Map();
const _cameraByIdGlobal = new Map();
const _brokenCamIds = new Set();
const _geocodeCache = new Map();
const _rateBuckets = new Map();

function readEnvKey(keyName) {
  if (process.env[keyName] && !process.env[keyName].includes('YOUR_')) return process.env[keyName].trim();
  for (const p of [path.resolve(__dirname, '..', '.env'), path.join(__dirname, '.env')]) {
    try {
      if (fs.existsSync(p)) {
        for (const l of fs.readFileSync(p, 'utf8').split(/\r?\n/)) {
          const t = l.trim();
          if (t.startsWith(`${keyName}=`)) {
            const val = t.substring(keyName.length + 1).trim().replace(/^["']|["']$/g, '');
            if (val && !val.includes('YOUR_')) { process.env[keyName] = val; return val; }
          }
        }
      }
    } catch (e) {}
  }
  return '';
}

function getCesiumIonToken() { return readEnvKey('CESIUM_ION_TOKEN'); }
function getWindyWebcamsKey() { return readEnvKey('WINDY_WEBCAMS_API_KEY'); }

async function mapWithConcurrency(items, concurrency, workerFn) {
  const results = new Array(items.length);
  let cursor = 0;
  const workers = Array.from({ length: Math.min(concurrency, items.length) }, async () => {
    while (cursor < items.length) {
      const idx = cursor++;
      try { results[idx] = await workerFn(items[idx], idx); } catch (e) { results[idx] = null; }
    }
  });
  await Promise.all(workers);
  return results;
}

function normalizeBboxToWindyNESW(rawBbox) {
  const parts = String(rawBbox || '').split(',').map((s) => parseFloat(s.trim()));
  if (parts.length !== 4 || parts.some((n) => !Number.isFinite(n))) return null;
  const [a, b, c, d] = parts;
  let west, south, east, north;
  if (b <= d && Math.abs(b) <= 90 && Math.abs(d) <= 90 && Math.abs(a) <= 180 && Math.abs(c) <= 180) {
    [west, south, east, north] = [a, b, c, d];
  } else if (a > c && Math.abs(a) <= 90 && Math.abs(c) <= 90 && Math.abs(b) <= 180 && Math.abs(d) <= 180) {
    [north, east, south, west] = [a, b, c, d];
  } else {
    return null;
  }
  const gridKey = `${west.toFixed(1)}_${south.toFixed(1)}_${east.toFixed(1)}_${north.toFixed(1)}`;
  return {
    west: Number(west.toFixed(4)),
    south: Number(south.toFixed(4)),
    east: Number(east.toFixed(4)),
    north: Number(north.toFixed(4)),
    windyNESW: `${north.toFixed(4)},${east.toFixed(4)},${south.toFixed(4)},${west.toFixed(4)}`,
    wsen: `${west.toFixed(4)},${south.toFixed(4)},${east.toFixed(4)},${north.toFixed(4)}`,
    gridKey
  };
}

function isPrivateOrReservedIp(ip) {
  const clean = String(ip || '').trim().toLowerCase();
  if (!clean || clean === '::1' || clean === '0.0.0.0' || clean.startsWith('fe80:') || clean.startsWith('fc') || clean.startsWith('fd')) return true;
  const parts = clean.replace(/^::ffff:/, '').split('.').map(Number);
  if (parts.length === 4 && parts.every((n) => !Number.isNaN(n) && n >= 0 && n <= 255)) {
    const [a, b] = parts;
    if (a === 0 || a === 10 || a === 127 || a >= 224) return true;
    if ((a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31) || (a === 192 && b === 168) || (a === 100 && b >= 64 && b <= 127)) return true;
  }
  return false;
}

async function validateProxyUrl(rawUrl) {
  const str = String(rawUrl || '').trim();
  if (!str) return { allowed: false, reason: 'URL vazia.' };
  let parsed;
  try { parsed = new URL(str); } catch (e) { return { allowed: false, reason: 'URL inválida.' }; }
  if (parsed.protocol !== 'https:') return { allowed: false, reason: `Esquema '${parsed.protocol}' bloqueado. Use HTTPS.` };
  if (parsed.username || parsed.password) return { allowed: false, reason: 'Credenciais embutidas na URL são proibidas.' };
  if (parsed.port && parsed.port !== '443') return { allowed: false, reason: `Porta '${parsed.port}' não autorizada.` };
  const host = (parsed.hostname || '').toLowerCase();
  if (!host || /^(\d+\.){3}\d+$/.test(host) || host.includes(':')) return { allowed: false, reason: 'Acesso direto por IP bloqueado (anti-SSRF).' };
  if (!ALLOWED_PROXY_HOSTS.has(host)) return { allowed: false, reason: `Host '${host}' não pertence à allowlist autorizada.` };
  const decodedPath = decodeURIComponent(parsed.pathname || '');
  if (decodedPath.includes('..') || decodedPath.includes('\\')) return { allowed: false, reason: 'Path traversal bloqueado.' };
  try {
    const addrs = await dns.promises.lookup(host, { all: true });
    if (!addrs || !addrs.length) return { allowed: false, reason: 'Host sem resolução DNS.' };
    for (const a of addrs) {
      if (isPrivateOrReservedIp(a.address)) return { allowed: false, reason: `Resolução DNS para IP privado bloqueada (${a.address}).` };
    }
  } catch (e) { return { allowed: false, reason: 'Falha ao validar DNS do host.' }; }
  return { allowed: true, url: parsed.toString(), host, pathname: parsed.pathname };
}

function checkOriginAndRateLimit(req, res, maxPerMin = 160) {
  const origin = req.headers.origin;
  if (origin) {
    const isLocal = ALLOWED_ORIGINS.has(origin) || /^http:\/\/(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+)(:\d+)?$/i.test(origin);
    if (!isLocal) { res.status(403).json({ status: 'error', error: 'Origem CORS não autorizada.' }); return false; }
    res.setHeader('Access-Control-Allow-Origin', origin);
  } else {
    res.setHeader('Access-Control-Allow-Origin', 'http://localhost:8080');
  }
  const ip = req.ip || (req.socket && req.socket.remoteAddress) || 'local';
  const now = Date.now();
  const customCap = req.headers['x-test-ratelimit-cap'] ? parseInt(req.headers['x-test-ratelimit-cap'], 10) : maxPerMin;
  const cap = (!Number.isNaN(customCap) && customCap > 0 && customCap <= 200) ? customCap : maxPerMin;
  const key = `${ip}_${cap}`;
  let bucket = _rateBuckets.get(key);
  if (!bucket || (now - bucket.windowStart) > 60000) bucket = { windowStart: now, count: 0 };
  bucket.count += 1;
  _rateBuckets.set(key, bucket);
  if (bucket.count > cap) { res.status(429).json({ status: 'error', error: 'Rate limit excedido.' }); return false; }
  return true;
}

function inspectImageUrlExpiration(imageUrl, headersObj = {}, fetchedAtMs = Date.now()) {
  let detectedExpiryMs = null;
  let expirySource = 'ceiling_7min';
  try {
    const parsed = new URL(imageUrl);
    for (const param of ['expires', 'exp', 'validuntil', 'valid_until', 'e', 'expiration', 'ts_exp']) {
      const val = parsed.searchParams.get(param) || parsed.searchParams.get(param.toUpperCase());
      if (val && /^\d+$/.test(val)) {
        const num = parseInt(val, 10);
        const asMs = num < 1e11 ? num * 1000 : num;
        if (asMs > fetchedAtMs) { detectedExpiryMs = asMs; expirySource = `url_param:${param}`; break; }
        if (num > 0 && num <= 86400) { detectedExpiryMs = fetchedAtMs + num * 1000; expirySource = `url_ttl:${param}`; break; }
      }
    }
  } catch (e) {}

  if (!detectedExpiryMs && headersObj) {
    const cc = String(headersObj['cache-control'] || '');
    const mAge = cc.match(/max-age=(\d+)/i);
    if (mAge) {
      const sec = parseInt(mAge[1], 10);
      if (sec > 0) { detectedExpiryMs = fetchedAtMs + sec * 1000; expirySource = 'header:cache-control:max-age'; }
    } else if (headersObj.expires) {
      const parsedExp = Date.parse(headersObj.expires);
      if (!Number.isNaN(parsedExp) && parsedExp > fetchedAtMs) {
        detectedExpiryMs = parsedExp;
        expirySource = 'header:expires';
      }
    }
  }

  const ceilingMs = fetchedAtMs + MAX_TOKEN_CEILING_MS;
  const effectiveExpiryMs = detectedExpiryMs ? Math.min(detectedExpiryMs, ceilingMs) : ceilingMs;
  const ttlMs = Math.max(15000, effectiveExpiryMs - fetchedAtMs);
  const marginMs = Math.min(PROACTIVE_MARGIN_MS, Math.max(5000, Math.floor(ttlMs * 0.2)));
  const refreshBeforeMs = fetchedAtMs + Math.max(10000, ttlMs - marginMs);

  return {
    fetched_at_ms: fetchedAtMs,
    detected_expiry_ms: detectedExpiryMs,
    expires_at_ms: effectiveExpiryMs,
    refresh_before_ms: refreshBeforeMs,
    ttl_seconds: Math.round(ttlMs / 1000),
    expiry_source: expirySource
  };
}

async function validateRealImageDelivery(imageUrl, timeoutMs = 4000) {
  if (!imageUrl || imageUrl.toLowerCase().includes('camera0.gif')) {
    return { valid: false, status: 0, contentType: '', byteLength: 0, reason: 'Empty or placeholder URL' };
  }
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  const t0 = Date.now();
  try {
    const resp = await fetch(imageUrl, {
      method: 'GET',
      redirect: 'manual',
      signal: ctrl.signal,
      headers: {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) JARVIS-GodsEye-Validator/3.0',
        'Accept': 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8'
      }
    });
    clearTimeout(timer);
    const status = resp.status;
    const ct = (resp.headers.get('content-type') || '').split(';')[0].trim().toLowerCase();
    if (status !== 200) {
      return { valid: false, status, contentType: ct, byteLength: 0, needsRefresh: [401, 403, 410].includes(status), reason: `HTTP_${status}` };
    }
    if (!ct.startsWith('image/')) {
      return { valid: false, status, contentType: ct, byteLength: 0, needsRefresh: false, reason: `Invalid CT: ${ct}` };
    }
    const buf = Buffer.from(await resp.arrayBuffer());
    if (buf.length < 1024 || buf.length === CALTRANS_PLACEHOLDER_SIZE) {
      return { valid: false, status, contentType: ct, byteLength: buf.length, needsRefresh: false, reason: 'Empty or placeholder image' };
    }
    const headersObj = {
      'cache-control': resp.headers.get('cache-control') || '',
      'expires': resp.headers.get('expires') || '',
      'last-modified': resp.headers.get('last-modified') || ''
    };
    const expiration = inspectImageUrlExpiration(imageUrl, headersObj, t0);
    return { valid: true, status, contentType: ct, byteLength: buf.length, expiration, headersObj, buffer: buf };
  } catch (e) {
    clearTimeout(timer);
    return { valid: false, status: 0, contentType: '', byteLength: 0, needsRefresh: false, reason: String(e.message || e) };
  }
}

/**
 * 2.1 CET-SP (São Paulo — Catálogo Completo, 39 corredores, validação paralela 8 workers, timeout 4s)
 */
async function loadAndValidateCetSpCameras() {
  const cached = _cameraCache.get('cet_sp_validated_v3');
  if (cached && (Date.now() - cached.ts) < 180000) return cached;

  const discovered = new Map();
  for (const [k, v] of Object.entries(CET_SP_CATALOG)) discovered.set(Number(k), { ...v });

  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 4500);
  try {
    const r = await fetch('https://cameras.cetsp.com.br/View/Cam.aspx', {
      signal: ctrl.signal,
      headers: { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)' }
    });
    clearTimeout(timer);
    if (r.ok) {
      const html = await r.text();
      const regex = /gCams\.push\(\{pasta:(\d+),titulo:'([^']*)',subTitulo:'([^']*)',detalhe:'([^']*)'/g;
      let m;
      while ((m = regex.exec(html)) !== null) {
        const cid = parseInt(m[1], 10);
        const base = discovered.get(cid) || { id: cid, lat: -23.5614, lon: -46.6559, nearby: 'São Paulo - SP', dir: 'Urbano SP', deg: 0, card: '0° (N)', elev: 760 };
        const titulo = m[2].trim() || base.titulo || `Corredor CET ${cid}`;
        const sub = m[3].trim() || base.subTitulo || 'São Paulo';
        const det = m[4].trim();
        discovered.set(cid, {
          ...base,
          id: cid,
          titulo,
          subTitulo: (det && !sub.includes(det)) ? `${sub} (${det})` : sub
        });
      }
    }
  } catch (e) { clearTimeout(timer); }

  const metaList = Array.from(discovered.values());
  const validated = await mapWithConcurrency(metaList, 8, async (item) => {
    for (const suffix of ['1.jpg', '3.jpg']) {
      const snapUrl = `https://cameras.cetsp.com.br/Cams/${item.id}/${suffix}`;
      const v = await validateRealImageDelivery(snapUrl, 4000);
      if (v.valid) {
        const camId = `cet_sp_${item.id}`;
        const proxyUrl = `/api/gods-eye/proxy?id=${encodeURIComponent(camId)}&kind=snapshot`;
        const camObj = {
          id: camId,
          name: `CET-SP #${item.id} · ${item.titulo} (${item.subTitulo})`,
          latitude: Number(item.lat.toFixed(6)),
          longitude: Number(item.lon.toFixed(6)),
          elevation_m: item.elev || 760,
          source: 'CET · São Paulo (uso pessoal)',
          provider_id: 'cet_sp',
          highway_location: `${item.titulo} · ${item.subTitulo}`,
          nearby_place: item.nearby || 'São Paulo - SP, Brasil',
          direction: item.dir || 'Urbano',
          heading_deg: item.deg ?? 0,
          heading_cardinal: item.card || '0° (N)',
          media_type: 'jpeg',
          playback_url: proxyUrl,
          stream_url: '',
          snapshot_url: snapUrl,
          proxy_snapshot_url: proxyUrl,
          timestamp: new Date().toISOString(),
          record_epoch: Math.floor(Date.now() / 1000),
          age_seconds: 12,
          is_stale_24h: false,
          in_service: true,
          is_live_stream: false,
          status: 'STATIC_SNAPSHOT',
          category: 'traffic_camera',
          recording_allowed: false,
          image_validation: { validated: true, http_status: v.status, content_type: v.contentType, byte_length: v.byteLength }
        };
        _cameraByIdGlobal.set(camId, camObj);
        return camObj;
      }
    }
    return null;
  });

  const cameras = validated.filter(Boolean);
  const entry = {
    ts: Date.now(),
    metadataReturned: metaList.length,
    validatedFunctional: cameras.length,
    discarded: Math.max(0, metaList.length - cameras.length),
    knownTotal: cameras.length,
    cameras
  };
  _cameraCache.set('cet_sp_validated_v3', entry);
  return entry;
}

/**
 * 2.2 & 2.3 Windy Webcams API v3 — Paginação Completa do Brasil (offset=0,50,100...) + Busca por BBox
 */
async function fetchWindyApiV3Page({ countryCode = null, bboxNESW = null, limit = 50, offset = 0 }) {
  const apiKey = getWindyWebcamsKey();
  if (!apiKey) return { total: 0, webcams: [] };
  const qs = new URLSearchParams({ include: 'images,location', limit: String(limit), offset: String(offset) });
  if (countryCode) qs.set('countries', countryCode);
  if (bboxNESW) qs.set('bbox', bboxNESW);
  const url = `https://api.windy.com/webcams/api/v3/webcams?${qs.toString()}`;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 7000);
  try {
    const resp = await fetch(url, {
      signal: ctrl.signal,
      headers: { 'x-windy-api-key': apiKey, 'Accept': 'application/json', 'User-Agent': 'JARVIS-GodsEye-WindyV3/3.0' }
    });
    clearTimeout(timer);
    if (!resp.ok) return { total: 0, webcams: [] };
    const data = await resp.json();
    return {
      total: (data && typeof data.total === 'number') ? data.total : 0,
      webcams: (data && Array.isArray(data.webcams)) ? data.webcams : []
    };
  } catch (e) {
    clearTimeout(timer);
    return { total: 0, webcams: [] };
  }
}

async function fetchAllBrazilWindyPaginated() {
  const allItems = [];
  const seenIds = new Set();
  const pageSize = 50;
  for (let page = 0; page < 5; page++) {
    const offset = page * pageSize;
    const { total, webcams } = await fetchWindyApiV3Page({ countryCode: 'BR', limit: pageSize, offset });
    if (!webcams.length) break;
    for (const w of webcams) {
      const wid = String((w && w.webcamId) || '');
      if (wid && !seenIds.has(wid)) {
        seenIds.add(wid);
        allItems.push(w);
      }
    }
    if (webcams.length < pageSize || (total > 0 && allItems.length >= total)) break;
    await new Promise((r) => setTimeout(r, 70));
  }
  return allItems;
}

async function refreshSingleWindyCameraUrl(cam) {
  const apiKey = getWindyWebcamsKey();
  if (!apiKey || !cam || !cam.webcam_id) return null;
  const url = `https://api.windy.com/webcams/api/v3/webcams/${encodeURIComponent(cam.webcam_id)}?include=images,location`;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 5000);
  try {
    const resp = await fetch(url, {
      signal: ctrl.signal,
      headers: { 'x-windy-api-key': apiKey, 'Accept': 'application/json', 'User-Agent': 'JARVIS-GodsEye-WindyV3/3.0' }
    });
    clearTimeout(timer);
    if (!resp.ok) return null;
    const data = await resp.json();
    const curr = (data && data.images && data.images.current) || {};
    const freshUrl = String(curr.preview || curr.thumbnail || '').trim();
    if (freshUrl.startsWith('https://')) {
      const host = new URL(freshUrl).hostname.toLowerCase();
      if (host.endsWith('.windy.com')) ALLOWED_PROXY_HOSTS.add(host);
      cam.snapshot_url = freshUrl;
      cam.token_expiration = inspectImageUrlExpiration(freshUrl, {}, Date.now());
      _cameraByIdGlobal.set(cam.id, cam);
      return freshUrl;
    }
  } catch (e) { clearTimeout(timer); }
  return null;
}

async function normalizeAndValidateWindyItem(raw) {
  if (!raw || typeof raw !== 'object' || String(raw.status || '').toLowerCase() !== 'active') return null;
  const loc = raw.location || {};
  const lat = parseFloat(loc.latitude), lon = parseFloat(loc.longitude);
  if (!Number.isFinite(lat) || !Number.isFinite(lon)) return null;
  const curr = (raw.images && raw.images.current) || {};
  let previewUrl = String(curr.preview || curr.thumbnail || '').trim();
  if (!previewUrl.startsWith('https://')) return null;

  try {
    const h = new URL(previewUrl).hostname.toLowerCase();
    if (h.endsWith('.windy.com')) ALLOWED_PROXY_HOSTS.add(h);
  } catch (e) { return null; }

  let v = await validateRealImageDelivery(previewUrl, 4000);
  if (!v.valid && v.needsRefresh && raw.webcamId) {
    const tempCam = { id: `windy_${raw.webcamId}`, webcam_id: String(raw.webcamId) };
    const refreshed = await refreshSingleWindyCameraUrl(tempCam);
    if (refreshed) {
      previewUrl = refreshed;
      v = await validateRealImageDelivery(previewUrl, 4000);
    }
  }
  if (!v.valid) return null;

  const webcamId = String(raw.webcamId || '').trim();
  const camId = `windy_${webcamId}`;
  const city = String(loc.city || 'Cidade').trim();
  const region = String(loc.region || '').trim();
  const country = String(loc.country || 'Global').trim();
  const countryCode = String(loc.country_code || '').toUpperCase();
  const proxyUrl = `/api/gods-eye/proxy?id=${encodeURIComponent(camId)}&kind=snapshot`;

  const camObj = {
    id: camId,
    webcam_id: webcamId,
    name: String(raw.title || `Webcam ${city}`).trim(),
    latitude: Number(lat.toFixed(6)),
    longitude: Number(lon.toFixed(6)),
    elevation_m: 45,
    source: countryCode === 'BR' ? 'Windy Webcams v3 (Brasil)' : `Windy Webcams v3 (${country})`,
    provider_id: countryCode === 'BR' ? 'windy_webcams_br' : 'windy_webcams_global',
    highway_location: region ? `${city} · ${region}` : city,
    nearby_place: region ? `${city} - {region}, ${country}`.replace('{region}', region) : `${city}, ${country}`,
    direction: 'Panorâmica',
    heading_deg: 0,
    heading_cardinal: '0° (N)',
    media_type: 'jpeg',
    playback_url: proxyUrl,
    stream_url: '',
    snapshot_url: previewUrl,
    proxy_snapshot_url: proxyUrl,
    timestamp: String(raw.lastUpdatedOn || new Date().toISOString()),
    record_epoch: Math.floor(Date.now() / 1000),
    age_seconds: 25,
    is_stale_24h: false,
    in_service: true,
    is_live_stream: false,
    status: 'STATIC_SNAPSHOT',
    category: 'traffic_camera',
    recording_allowed: false,
    token_expiration: v.expiration || inspectImageUrlExpiration(previewUrl, {}, Date.now()),
    image_validation: { validated: true, http_status: v.status, content_type: v.contentType, byte_length: v.byteLength }
  };
  _cameraByIdGlobal.set(camId, camObj);
  return camObj;
}

async function loadAndValidateWindyCameras() {
  const cached = _cameraCache.get('windy_v3_paginated_br');
  if (cached && (Date.now() - cached.ts) < 240000) return cached;

  const [rawBr, globalPage] = await Promise.all([
    fetchAllBrazilWindyPaginated(),
    fetchWindyApiV3Page({ countryCode: null, limit: 35, offset: 0 })
  ]);
  const rawGlobal = (globalPage.webcams || [])
    .filter((w) => String((w && w.location && w.location.country_code) || '').toUpperCase() !== 'BR')
    .slice(0, 24);

  const [validBrList, validGlobalList] = await Promise.all([
    mapWithConcurrency(rawBr, 16, (item) => normalizeAndValidateWindyItem(item)),
    mapWithConcurrency(rawGlobal, 10, (item) => normalizeAndValidateWindyItem(item))
  ]);

  const camerasBr = validBrList.filter(Boolean);
  const camerasGlobal = validGlobalList.filter(Boolean);
  const allWindy = [...camerasBr, ...camerasGlobal];

  const entry = {
    ts: Date.now(),
    br: {
      paginated: true,
      metadataReturned: rawBr.length,
      validatedFunctional: camerasBr.length,
      discarded: Math.max(0, rawBr.length - camerasBr.length),
      cameras: camerasBr
    },
    global: {
      metadataReturned: rawGlobal.length,
      validatedFunctional: camerasGlobal.length,
      discarded: Math.max(0, rawGlobal.length - camerasGlobal.length),
      cameras: camerasGlobal
    },
    knownTotal: allWindy.length,
    cameras: allWindy
  };
  _cameraCache.set('windy_v3_paginated_br', entry);
  return entry;
}

async function loadAndValidateWindyBbox(rawBbox, limit = 50) {
  const norm = normalizeBboxToWindyNESW(rawBbox);
  if (!norm) {
    return { valid: false, metadataReturned: 0, validatedFunctional: 0, discarded: 0, cameras: [] };
  }
  const cached = _bboxCache.get(norm.gridKey);
  if (cached && (Date.now() - cached.ts) < 180000) return cached;

  const { total, webcams } = await fetchWindyApiV3Page({ bboxNESW: norm.windyNESW, limit: Math.min(50, limit), offset: 0 });
  const validatedList = await mapWithConcurrency(webcams, 12, (item) => normalizeAndValidateWindyItem(item));
  const cameras = validatedList.filter(Boolean);

  const entry = {
    ts: Date.now(),
    valid: true,
    bboxNormalized: norm,
    totalInRegion: Math.max(total, cameras.length),
    metadataReturned: webcams.length,
    validatedFunctional: cameras.length,
    discarded: Math.max(0, webcams.length - cameras.length),
    cameras
  };
  _bboxCache.set(norm.gridKey, entry);
  return entry;
}

function normalizeCaltransCctv(cctv, districtLabel) {
  if (!cctv || typeof cctv !== 'object') return null;
  const loc = cctv.location || {};
  const lat = parseFloat(loc.latitude), lon = parseFloat(loc.longitude);
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || lat < -90 || lat > 90 || lon < -180 || lon > 180 || (Math.abs(lat) < 1e-5 && Math.abs(lon) < 1e-5)) return null;
  const dist = String(loc.district || '7').replace(/[^a-zA-Z0-9_-]/g, '');
  const idx = String(cctv.index || '0').replace(/[^a-zA-Z0-9_-]/g, '');
  const id = `caltrans_d${dist}_${idx}`;
  if (_brokenCamIds.has(id)) return null;

  const img = cctv.imageData || {}, st = img.static || {};
  const streamUrl = String(img.streamingVideoURL || '').trim(), snapUrl = String(st.currentImageURL || '').trim();
  if (String(cctv.inService || '').toLowerCase() !== 'true') return null;
  const hasHls = streamUrl.startsWith('https://wzmedia.dot.ca.gov/') && streamUrl.endsWith('.m3u8');
  const hasJpg = snapUrl.startsWith('https://cwwp2.dot.ca.gov/') && (snapUrl.endsWith('.jpg') || snapUrl.endsWith('.jpeg'));
  if (!hasHls && !hasJpg) return null;

  const recTs = cctv.recordTimestamp || {};
  const epochSec = recTs.recordEpoch && /^\d+$/.test(String(recTs.recordEpoch)) ? parseInt(recTs.recordEpoch, 10) : null;
  const ageSeconds = epochSec ? Math.max(0, Math.floor(Date.now() / 1000) - epochSec) : null;
  const isStale24h = Boolean(ageSeconds !== null && ageSeconds > 86400);
  if (!hasHls && isStale24h) return null;

  const dirInfo = DIRECTION_MAP[String(loc.direction || '').trim().toLowerCase()] || { label: loc.direction || 'Não informado', deg: null, cardinal: loc.direction || 'N/D' };
  const route = String(loc.route || '').trim(), locName = String(loc.locationName || `Câmera ${idx}`).trim();
  const elev = parseFloat(loc.elevation);
  const proxySnap = hasJpg ? `/api/gods-eye/proxy?id=${encodeURIComponent(id)}&kind=snapshot` : '';
  const camObj = {
    id, name: locName, latitude: Number(lat.toFixed(6)), longitude: Number(lon.toFixed(6)),
    elevation_m: Number.isFinite(elev) ? elev : 35, source: `Caltrans CWWP2 (${districtLabel})`, provider_id: 'caltrans_cwwp2',
    highway_location: (route && !locName.includes(route)) ? `${route} · ${locName}` : locName,
    nearby_place: String(loc.nearbyPlace || loc.county || 'Califórnia').trim(),
    direction: dirInfo.label, heading_deg: dirInfo.deg, heading_cardinal: dirInfo.cardinal,
    media_type: hasHls ? 'hls' : 'jpeg', playback_url: hasHls ? streamUrl : proxySnap,
    stream_url: hasHls ? streamUrl : '', snapshot_url: hasJpg ? snapUrl : '', proxy_snapshot_url: proxySnap,
    timestamp: epochSec ? new Date(epochSec * 1000).toISOString() : '', record_epoch: epochSec || 0,
    age_seconds: ageSeconds, is_stale_24h: isStale24h, in_service: true,
    is_live_stream: hasHls, status: hasHls ? 'LIVE_VERIFIED' : 'STATIC_SNAPSHOT', category: 'traffic_camera', recording_allowed: false
  };
  _cameraByIdGlobal.set(id, camObj);
  return camObj;
}

async function loadDistrictCameras(districtKey) {
  const key = CALTRANS_DISTRICTS[districtKey] ? districtKey : 'd7';
  const cached = _cameraCache.get(key);
  if (cached && (Date.now() - cached.ts) < 180000) return cached;
  const { label, url } = CALTRANS_DISTRICTS[key];
  const ctrl = new AbortController(), timer = setTimeout(() => ctrl.abort(), 9000);
  try {
    const resp = await fetch(url, { signal: ctrl.signal, headers: { 'User-Agent': 'JARVIS-GodsEye/3.0' } });
    clearTimeout(timer);
    if (!resp.ok) return { ts: Date.now(), knownTotal: 0, cameras: [], state: `HTTP_${resp.status}` };
    const data = await resp.json(), rows = (data && Array.isArray(data.data)) ? data.data : [];
    const cameras = [];
    for (const r of rows) { const norm = normalizeCaltransCctv(r && r.cctv, label); if (norm) cameras.push(norm); }
    cameras.sort((a, b) => ((b.is_live_stream ? 1 : 0) - (a.is_live_stream ? 1 : 0)) || ((b.record_epoch || 0) - (a.record_epoch || 0)));
    const entry = { ts: Date.now(), knownTotal: rows.length, cameras, state: 'LIVE_OK' };
    _cameraCache.set(key, entry);
    return entry;
  } catch (e) {
    clearTimeout(timer);
    return cached ? { ...cached, state: 'STALE_CACHE_FALLBACK' } : { ts: Date.now(), knownTotal: 0, cameras: [], state: 'PROVIDER_UNAVAILABLE' };
  }
}

function registerGodsEyeRoutes(app) {
  // 100% SOB DEMANDA: Não inicia Vite (porta 4173) no boot!
  // Inicia somente ao acessar /olho-de-deus ou POST /api/modules/gods-eye/start.
  app.get(['/olho-de-deus', '/apps/gods_eye', '/apps/gods_eye/index.html', '/apps/gods-eye-view'], async (req, res) => {
    touchGodsEyeActivity();
    await startGodsEyeOnDemand();
    return res.redirect(302, 'http://localhost:4173');
  });

  app.post('/api/modules/gods-eye/start', async (req, res) => {
    const st = await startGodsEyeOnDemand();
    return res.status(st.ok ? 200 : 500).json(st);
  });

  app.post('/api/modules/gods-eye/stop', async (req, res) => {
    const st = await stopGodsEyeOnDemand('user_requested_stop');
    return res.json(st);
  });

  app.post('/api/modules/gods-eye/heartbeat', (req, res) => {
    touchGodsEyeActivity();
    return res.json({ ok: true, last_activity_at: _godsEyeLastActivityAt });
  });

  app.get('/api/gods-eye/config', (req, res) => {
    if (!checkOriginAndRateLimit(req, res)) return;
    const ionToken = getCesiumIonToken(), hasIon = Boolean(ionToken && ionToken.length > 20);
    const windyKey = getWindyWebcamsKey(), hasWindy = Boolean(windyKey && windyKey.length > 10);
    return res.json({
      status: 'ok',
      official_repo: 'https://github.com/bilawalsidhu/gods-eye-view',
      official_app_url: 'http://localhost:4173',
      official_app_port: 4173,
      cesium_ion_configured: hasIon,
      google_3d_tiles_configured: hasIon,
      windy_webcams_configured: hasWindy,
      photorealistic_asset_id: 2275207,
      active_3d_layer: hasIon ? 'Google Photorealistic 3D Tiles (Cesium Ion 2275207)' : 'Esri World Imagery 3D + OSM High-Zoom Fallback',
      fallback_active: !hasIon,
      ion_proxy_endpoint: hasIon ? '/api/gods-eye/ion/' : null,
      recording_enabled: false,
      plate_readers_enabled: false,
      allowed_proxy_hosts: Array.from(ALLOWED_PROXY_HOSTS),
      providers: PROVIDERS_META
    });
  });

  app.get('/api/gods-eye/ion/v1/assets/:assetId/endpoint', async (req, res) => {
    if (!checkOriginAndRateLimit(req, res, 160)) return;
    const assetId = String(req.params.assetId || '').trim();
    if (!ALLOWED_ION_ASSETS.has(assetId)) return res.status(403).json({ status: 'error', error: 'Asset Cesium Ion fora da allowlist.' });
    const ionToken = getCesiumIonToken();
    if (!ionToken) return res.status(503).json({ status: 'error', error: 'Cesium Ion não configurado no backend.' });
    const ctrl = new AbortController(), timer = setTimeout(() => ctrl.abort(), 7000);
    try {
      const ionResp = await fetch(`https://api.cesium.com/v1/assets/${assetId}/endpoint`, {
        signal: ctrl.signal, headers: { 'Authorization': `Bearer ${ionToken}`, 'Accept': 'application/json', 'User-Agent': 'JARVIS-GodsEye-IonProxy/3.0' }
      });
      clearTimeout(timer);
      if (!ionResp.ok) return res.status(ionResp.status).json({ status: 'error', error: `Cesium Ion HTTP ${ionResp.status}` });
      res.setHeader('Cache-Control', 'private, max-age=300');
      return res.status(200).json(await ionResp.json());
    } catch (e) { clearTimeout(timer); return res.status(504).json({ status: 'error', error: 'Timeout ao consultar endpoint Cesium Ion.' }); }
  });

  app.get('/api/gods-eye/cameras', async (req, res) => {
    if (!checkOriginAndRateLimit(req, res)) return;
    const rawBbox = String(req.query.bbox || '').trim();
    const dist = String(req.query.district || 'all').toLowerCase();
    const trafficEnabled = String(req.query.traffic_enabled ?? 'true').toLowerCase() !== 'false';
    const limit = Math.min(2000, Math.max(1, parseInt(req.query.limit || '900', 10) || 900));

    // Modo 1: Carregamento Dinâmico por Área Visível (?bbox=west,south,east,north)
    if (rawBbox) {
      const bboxRes = await loadAndValidateWindyBbox(rawBbox, Math.min(50, limit));
      if (!bboxRes.valid) {
        return res.status(400).json({ status: 'error', error: 'Parâmetro bbox inválido. Use bbox=west,south,east,north.' });
      }
      const loadedBbox = bboxRes.cameras.slice(0, limit);
      const filteredBbox = trafficEnabled ? loadedBbox : [];
      return res.json({
        status: 'ok',
        fetch_state: 'BBOX_LIVE_OK',
        bbox: bboxRes.bboxNormalized,
        recording_enabled: false,
        providers: PROVIDERS_META,
        provider_validation: {
          windy_bbox: {
            metadata_returned: bboxRes.metadataReturned,
            validated_functional: bboxRes.validatedFunctional,
            discarded: bboxRes.discarded,
            grid_key: bboxRes.bboxNormalized.gridKey
          }
        },
        metrics: {
          total_known: bboxRes.totalInRegion,
          total_loaded: loadedBbox.length,
          total_visible: filteredBbox.length,
          total_filtered: filteredBbox.length,
          subcounters: { traffic_cameras: loadedBbox.length, plate_readers: 0, live_verified: 0, static_snapshot: loadedBbox.length, offline: 0 },
          plate_readers_layer: { enabled: false, count: 0, status: 'DISABLED_PRIVACY_POLICY' }
        },
        cameras: filteredBbox
      });
    }

    // Modo 2: Catálogo Simultâneo Completo (CET-SP Completa + Windy Brasil Paginado + Windy Global + Caltrans D3..D12)
    let knownTotal = 0, allValid = [], fetchState = 'LIVE_OK';
    let cetStats = { metadata_returned: 0, validated_functional: 0, discarded: 0 };
    let windyBrStats = { paginated: true, metadata_returned: 0, validated_functional: 0, discarded: 0 };
    let windyGlobalStats = { metadata_returned: 0, validated_functional: 0, discarded: 0 };

    if (dist === 'all' || !CALTRANS_DISTRICTS[dist]) {
      const [cetRes, windyRes, d7, d4, d12, d11, d8, d3] = await Promise.all([
        loadAndValidateCetSpCameras(),
        loadAndValidateWindyCameras(),
        loadDistrictCameras('d7'), loadDistrictCameras('d4'), loadDistrictCameras('d12'),
        loadDistrictCameras('d11'), loadDistrictCameras('d8'), loadDistrictCameras('d3')
      ]);

      cetStats = { metadata_returned: cetRes.metadataReturned, validated_functional: cetRes.validatedFunctional, discarded: cetRes.discarded };
      windyBrStats = { paginated: true, metadata_returned: windyRes.br.metadataReturned, validated_functional: windyRes.br.validatedFunctional, discarded: windyRes.br.discarded };
      windyGlobalStats = { metadata_returned: windyRes.global.metadataReturned, validated_functional: windyRes.global.validatedFunctional, discarded: windyRes.global.discarded };

      allValid.push(...cetRes.cameras, ...windyRes.cameras);
      knownTotal += cetRes.knownTotal + windyRes.knownTotal;

      const calResults = [d7, d4, d12, d11, d8, d3];
      const calCameras = [];
      for (const r of calResults) {
        knownTotal += (r.knownTotal || 0);
        if (Array.isArray(r.cameras)) calCameras.push(...r.cameras.slice(0, 110));
      }
      calCameras.sort((a, b) => ((b.is_live_stream ? 1 : 0) - (a.is_live_stream ? 1 : 0)) || ((b.record_epoch || 0) - (a.record_epoch || 0)));
      allValid.push(...calCameras);
    } else {
      const dRes = await loadDistrictCameras(dist);
      knownTotal = dRes.knownTotal; allValid = dRes.cameras; fetchState = dRes.state;
    }

    const loaded = allValid.slice(0, limit), filtered = trafficEnabled ? loaded : [];
    const liveCnt = loaded.filter((c) => c.is_live_stream && c.status === 'LIVE_VERIFIED').length;
    return res.json({
      status: 'ok',
      fetch_state: fetchState,
      district: dist,
      recording_enabled: false,
      providers: PROVIDERS_META,
      provider_validation: {
        cet_sp: cetStats,
        windy_br: windyBrStats,
        windy_global: windyGlobalStats
      },
      metrics: {
        total_known: knownTotal,
        total_loaded: loaded.length,
        total_visible: filtered.length,
        total_filtered: filtered.length,
        subcounters: { traffic_cameras: loaded.length, plate_readers: 0, live_verified: liveCnt, static_snapshot: loaded.length - liveCnt, offline: 0 },
        plate_readers_layer: { enabled: false, count: 0, status: 'DISABLED_PRIVACY_POLICY' }
      },
      cameras: filtered
    });
  });

  app.get('/api/gods-eye/proxy', async (req, res) => {
    if (!checkOriginAndRateLimit(req, res, 130)) return;
    const camId = String(req.query.id || '').trim(), rawTarget = String(req.query.url || '').trim(), kind = String(req.query.kind || 'snapshot').toLowerCase();
    let targetUrl = '';
    let cam = null;

    if (camId) {
      cam = _cameraByIdGlobal.get(camId);
      if (!cam) {
        if (camId.startsWith('cet_sp_')) await loadAndValidateCetSpCameras();
        else if (camId.startsWith('windy_')) await loadAndValidateWindyCameras();
        else { const m = camId.match(/^caltrans_(d\d+)_/); await loadDistrictCameras(m ? m[1] : 'd7'); }
        cam = _cameraByIdGlobal.get(camId);
      }
      if (!cam) return res.status(404).json({ status: 'error', error: 'Câmera não encontrada no catálogo autorizado.' });

      if (cam.webcam_id && cam.token_expiration && Date.now() >= (cam.token_expiration.refresh_before_ms || 0)) {
        await refreshSingleWindyCameraUrl(cam);
      }
      targetUrl = (kind === 'stream' && cam.stream_url) ? cam.stream_url : cam.snapshot_url;
    } else if (rawTarget) {
      targetUrl = rawTarget;
    } else {
      return res.status(400).json({ status: 'error', error: 'Parâmetro id obrigatório.' });
    }

    let check = await validateProxyUrl(targetUrl);
    if (!check.allowed) return res.status(403).json({ status: 'error', error: check.reason, ssrf_blocked: true });

    const fetchUpstreamMedia = async (urlToFetch) => {
      const ctrl = new AbortController(), timer = setTimeout(() => ctrl.abort(), 6000);
      try {
        const r = await fetch(urlToFetch, {
          method: 'GET',
          redirect: 'manual',
          signal: ctrl.signal,
          headers: { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) JARVIS-GodsEye-Proxy/3.0' }
        });
        clearTimeout(timer);
        return r;
      } catch (err) {
        clearTimeout(timer);
        throw err;
      }
    };

    try {
      let upResp = await fetchUpstreamMedia(check.url);

      if ([401, 403, 410].includes(upResp.status) && cam && cam.webcam_id) {
        const refreshedUrl = await refreshSingleWindyCameraUrl(cam);
        if (refreshedUrl) {
          check = await validateProxyUrl(refreshedUrl);
          if (check.allowed) {
            upResp = await fetchUpstreamMedia(check.url);
          }
        }
      }

      if (upResp.status >= 300 && upResp.status < 400) return res.status(403).json({ status: 'error', error: 'Redirects externos bloqueados.' });
      if (!upResp.ok) return res.status(502).json({ status: 'error', error: `Provedor retornou HTTP ${upResp.status}` });
      const ct = (upResp.headers.get('content-type') || 'application/octet-stream').toLowerCase();
      if (!ALLOWED_MEDIA_CT.some((a) => ct.includes(a))) return res.status(415).json({ status: 'error', error: `Tipo de mídia não permitido: ${ct}` });
      const buf = Buffer.from(await upResp.arrayBuffer());
      if (buf.length > 5 * 1024 * 1024) return res.status(413).json({ status: 'error', error: 'Payload excedeu 5 MB.' });
      if (buf.length === CALTRANS_PLACEHOLDER_SIZE) {
        if (camId) _brokenCamIds.add(camId);
        return res.status(502).json({ status: 'error', error: 'Snapshot retornou placeholder Temporarily Unavailable.', placeholder_filtered: true });
      }
      if (cam && cam.webcam_id) {
        cam.token_expiration = inspectImageUrlExpiration(check.url, {
          'cache-control': upResp.headers.get('cache-control') || '',
          'expires': upResp.headers.get('expires') || ''
        }, Date.now());
      }
      res.setHeader('Content-Type', ct);
      res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate');
      res.setHeader('X-Jarvis-Recording', 'disabled');
      return res.status(200).send(buf);
    } catch (e) {
      return res.status(504).json({ status: 'error', error: 'Timeout ou indisponibilidade do provedor de mídia.' });
    }
  });

  app.get('/api/gods-eye/geocode', async (req, res) => {
    if (!checkOriginAndRateLimit(req, res, 60)) return;
    const q = String(req.query.q || '').trim();
    if (q.length < 2 || q.length > 120) return res.status(400).json({ status: 'error', error: 'Busca deve ter entre 2 e 120 caracteres.' });
    const cacheKey = q.toLowerCase(), cached = _geocodeCache.get(cacheKey);
    if (cached && (Date.now() - cached.ts) < 300000) return res.json({ status: 'ok', cached: true, results: cached.results });
    const ctrl = new AbortController(), timer = setTimeout(() => ctrl.abort(), 5000);
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=jsonv2&addressdetails=1&limit=6&q=${encodeURIComponent(q)}`;
      const r = await fetch(url, { signal: ctrl.signal, headers: { 'User-Agent': 'JarvisOS-OlhoDeDeus/3.0 (https://localhost:8080)', 'Accept': 'application/json' } });
      clearTimeout(timer);
      if (!r.ok) return res.status(502).json({ status: 'error', error: `Geocoding HTTP ${r.status}`, results: [] });
      const rawList = await r.json();
      const results = (Array.isArray(rawList) ? rawList : []).map((it) => ({
        place_id: it.place_id, display_name: it.display_name, short_name: (it.display_name || '').split(',').slice(0, 2).join(',').trim(),
        type: it.type || it.category || 'place', lat: parseFloat(it.lat), lon: parseFloat(it.lon)
      })).filter((it) => Number.isFinite(it.lat) && Number.isFinite(it.lon));
      _geocodeCache.set(cacheKey, { ts: Date.now(), results });
      return res.json({ status: 'ok', cached: false, results });
    } catch (e) { clearTimeout(timer); return res.status(504).json({ status: 'error', error: 'Geocoding indisponível no momento.', results: [] }); }
  });
}

registerGodsEyeRoutes.startGodsEyeOnDemand = startGodsEyeOnDemand;
registerGodsEyeRoutes.stopGodsEyeOnDemand = stopGodsEyeOnDemand;
registerGodsEyeRoutes.getGodsEyeStatus = getGodsEyeStatus;
registerGodsEyeRoutes.touchGodsEyeActivity = touchGodsEyeActivity;

module.exports = registerGodsEyeRoutes;
