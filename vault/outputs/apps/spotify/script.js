// ═══════════════════════════════════════════════════════════════════════════
// SPOTIFY WEB PLAYER — CAMADA 2 (LÓGICA HTML5 <AUDIO>) & CAMADA 3 (DADOS ITUNES API)
// Conecta diretamente à iTunes Music API (https://itunes.apple.com/search?media=music&entity=song)
// e reproduz o stream de áudio real (.m4a / .mp3) via <audio id="spotify-audio-engine">
// ═══════════════════════════════════════════════════════════════════════════

(() => {
  const audioEngine = document.getElementById('spotify-audio-engine');
  const searchInput = document.getElementById('spSearchInput');
  const clearSearchBtn = document.getElementById('spClearSearchBtn');
  const tracksTableBody = document.getElementById('spTracksTableBody');
  const recentGrid = document.getElementById('spRecentGrid');
  const albumsRow = document.getElementById('spAlbumsRow');
  const artistsRow = document.getElementById('spArtistsRow');
  const playlistTitle = document.getElementById('spCurrentPlaylistTitle');
  const playlistEyebrow = document.getElementById('spCurrentPlaylistEyebrow');
  const trackCounter = document.getElementById('spTrackCounter');
  const likedCountText = document.getElementById('spLikedCountText');

  const nowCover = document.getElementById('spNowCover');
  const nowTitle = document.getElementById('spNowTitle');
  const nowArtist = document.getElementById('spNowArtist');
  const nowLikeBtn = document.getElementById('spNowLikeBtn');
  const playPauseBtn = document.getElementById('spPlayPauseBtn');
  const prevBtn = document.getElementById('spPrevBtn');
  const nextBtn = document.getElementById('spNextBtn');
  const shuffleBtn = document.getElementById('spShuffleBtn');
  const repeatBtn = document.getElementById('spRepeatBtn');
  const seekBar = document.getElementById('spSeekBar');
  const currentTimeEl = document.getElementById('spCurrentTime');
  const durationEl = document.getElementById('spDuration');
  const volumeBar = document.getElementById('spVolumeBar');
  const muteBtn = document.getElementById('spMuteBtn');
  const eqIndicator = document.getElementById('spEqIndicator');

  const STORAGE_LIKED_KEY = 'jarvis_spotify_liked_tracks_v1';

  let currentQueue = [];
  let currentIndex = -1;
  let isShuffle = false;
  let isRepeat = false;
  let searchDebounce = null;
  let likedTracks = [];

  try {
    likedTracks = JSON.parse(localStorage.getItem(STORAGE_LIKED_KEY) || '[]');
  } catch (e) {
    likedTracks = [];
  }

  function saveLikedTracks() {
    try {
      localStorage.setItem(STORAGE_LIKED_KEY, JSON.stringify(likedTracks));
    } catch (e) {}
    if (likedCountText) {
      likedCountText.textContent = `Playlist • ${likedTracks.length} música${likedTracks.length === 1 ? '' : 's'}`;
    }
  }

  function isTrackLiked(trackId) {
    return likedTracks.some((t) => String(t.trackId) === String(trackId));
  }

  function toggleLikeTrack(trackObj) {
    if (!trackObj || !trackObj.trackId) return;
    const idx = likedTracks.findIndex((t) => String(t.trackId) === String(trackObj.trackId));
    if (idx >= 0) {
      likedTracks.splice(idx, 1);
    } else {
      likedTracks.unshift(trackObj);
    }
    saveLikedTracks();
    renderTrackTable(currentQueue);
    updateNowPlayingLikeUI();
  }

  function updateNowPlayingLikeUI() {
    const activeTrack = currentQueue[currentIndex];
    if (!nowLikeBtn) return;
    if (activeTrack && isTrackLiked(activeTrack.trackId)) {
      nowLikeBtn.classList.add('liked');
    } else {
      nowLikeBtn.classList.remove('liked');
    }
  }

  function formatDurationMs(ms) {
    const totalSec = Math.max(1, Math.floor((ms || 30000) / 1000));
    const m = Math.floor(totalSec / 60);
    const s = totalSec % 60;
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  }

  function formatSeconds(sec) {
    if (!Number.isFinite(sec) || sec < 0) return '0:00';
    const total = Math.floor(sec);
    const m = Math.floor(total / 60);
    const s = total % 60;
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  }

  function updateGreeting() {
    const h = new Date().getHours();
    const greetEl = document.getElementById('spGreetingTitle');
    if (!greetEl) return;
    if (h >= 5 && h < 12) greetEl.textContent = 'Bom dia, Senhor Lukas';
    else if (h >= 12 && h < 18) greetEl.textContent = 'Boa tarde, Senhor Lukas';
    else greetEl.textContent = 'Boa noite, Senhor Lukas';
  }

  // CAMADA 3 (DADOS): Busca Músicas Reais com Áudio na iTunes Search API Oficial
  async function fetchItunesSongs(query, limit = 30) {
    const url = `https://itunes.apple.com/search?term=${encodeURIComponent(query)}&media=music&entity=song&limit=${limit}&country=BR`;
    const res = await fetch(url);
    if (!res.ok) throw new Error('Falha na consulta iTunes API');
    const data = await res.json();
    return (data.results || [])
      .filter((item) => item.previewUrl && item.trackName)
      .map((item) => ({
        trackId: item.trackId,
        trackName: item.trackName,
        artistName: item.artistName || 'Artista Spotify',
        collectionName: item.collectionName || 'Single Oficial',
        artworkHd: (item.artworkUrl100 || '').replace('100x100bb', '600x600bb'),
        previewUrl: item.previewUrl,
        trackTimeMillis: item.trackTimeMillis || 30000
      }));
  }

  function renderRecentGrid(tracks) {
    if (!recentGrid) return;
    const topSix = tracks.slice(0, 6);
    recentGrid.innerHTML = topSix
      .map(
        (t, idx) => `
      <div class="sp-recent-item" data-idx="${idx}">
        <img src="${t.artworkHd}" alt="${t.trackName}" loading="lazy" />
        <div class="sp-recent-info">
          <strong>${t.trackName}</strong>
          <span>${t.artistName}</span>
        </div>
        <div class="sp-mini-play">▶</div>
      </div>
    `
      )
      .join('');

    recentGrid.querySelectorAll('.sp-recent-item').forEach((card) => {
      card.addEventListener('click', () => {
        const idx = Number(card.getAttribute('data-idx') || 0);
        playTrackAtIndex(idx);
      });
    });
  }

  function renderTrackTable(tracks) {
    if (!tracksTableBody) return;
    if (trackCounter) {
      trackCounter.textContent = `${tracks.length} faixas com áudio real disponíveis`;
    }
    tracksTableBody.innerHTML = tracks
      .map((t, idx) => {
        const isCurrent = idx === currentIndex;
        const liked = isTrackLiked(t.trackId);
        return `
        <tr class="sp-track-row ${isCurrent ? 'playing' : ''}" data-idx="${idx}">
          <td class="col-num">${isCurrent && !audioEngine.paused ? '♫' : idx + 1}</td>
          <td>
            <div class="sp-track-cell">
              <img src="${t.artworkHd}" alt="${t.trackName}" loading="lazy" />
              <div>
                <div class="sp-track-name">${t.trackName}</div>
                <div class="sp-track-artist">${t.artistName}</div>
              </div>
            </div>
          </td>
          <td class="col-album">${t.collectionName}</td>
          <td class="col-like">
            <button class="sp-row-like-btn ${liked ? 'liked' : ''}" data-like-idx="${idx}" title="Curtir música">♥</button>
          </td>
          <td class="col-dur">${formatDurationMs(t.trackTimeMillis)}</td>
        </tr>
      `;
      })
      .join('');

    tracksTableBody.querySelectorAll('.sp-track-row').forEach((row) => {
      row.addEventListener('click', (e) => {
        if (e.target.closest('.sp-row-like-btn')) return;
        const idx = Number(row.getAttribute('data-idx') || 0);
        playTrackAtIndex(idx);
      });
    });

    tracksTableBody.querySelectorAll('.sp-row-like-btn').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        const idx = Number(btn.getAttribute('data-like-idx') || 0);
        toggleLikeTrack(currentQueue[idx]);
      });
    });
  }

  function renderAlbumsAndArtists(tracks) {
    if (albumsRow) {
      const uniqueAlbums = [];
      const seenAlbums = new Set();
      for (const t of tracks) {
        const key = `${t.collectionName}__${t.artistName}`;
        if (!seenAlbums.has(key)) {
          seenAlbums.add(key);
          uniqueAlbums.push(t);
        }
        if (uniqueAlbums.length >= 6) break;
      }
      albumsRow.innerHTML = uniqueAlbums
        .map((t) => {
          const idx = tracks.findIndex((x) => x.trackId === t.trackId);
          return `
          <div class="sp-media-card" data-idx="${idx}">
            <div class="sp-card-img-wrap">
              <img src="${t.artworkHd}" alt="${t.collectionName}" loading="lazy" />
              <button class="sp-card-play-fab">▶</button>
            </div>
            <h3>${t.collectionName}</h3>
            <p>${t.artistName}</p>
          </div>
        `;
        })
        .join('');

      albumsRow.querySelectorAll('.sp-media-card').forEach((card) => {
        card.addEventListener('click', () => {
          playTrackAtIndex(Number(card.getAttribute('data-idx') || 0));
        });
      });
    }

    if (artistsRow) {
      const uniqueArtists = [];
      const seenArtists = new Set();
      for (const t of tracks) {
        if (!seenArtists.has(t.artistName)) {
          seenArtists.add(t.artistName);
          uniqueArtists.push(t);
        }
        if (uniqueArtists.length >= 6) break;
      }
      artistsRow.innerHTML = uniqueArtists
        .map((t) => {
          const idx = tracks.findIndex((x) => x.trackId === t.trackId);
          return `
          <div class="sp-media-card" data-idx="${idx}">
            <div class="sp-card-img-wrap artist-circle">
              <img src="${t.artworkHd}" alt="${t.artistName}" loading="lazy" />
              <button class="sp-card-play-fab">▶</button>
            </div>
            <h3>${t.artistName}</h3>
            <p>Artista</p>
          </div>
        `;
        })
        .join('');

      artistsRow.querySelectorAll('.sp-media-card').forEach((card) => {
        card.addEventListener('click', () => {
          playTrackAtIndex(Number(card.getAttribute('data-idx') || 0));
        });
      });
    }
  }

  function playTrackAtIndex(idx) {
    if (!currentQueue.length || idx < 0 || idx >= currentQueue.length) return;
    currentIndex = idx;
    const track = currentQueue[currentIndex];
    if (!track || !track.previewUrl) return;

    audioEngine.src = track.previewUrl;
    audioEngine.play().catch(() => {});

    if (nowCover) nowCover.src = track.artworkHd;
    if (nowTitle) nowTitle.textContent = track.trackName;
    if (nowArtist) nowArtist.textContent = `${track.artistName} • ${track.collectionName}`;
    updateNowPlayingLikeUI();
    renderTrackTable(currentQueue);
  }

  function togglePlayPause() {
    if (!audioEngine.src && currentQueue.length > 0) {
      playTrackAtIndex(0);
      return;
    }
    if (audioEngine.paused) {
      audioEngine.play().catch(() => {});
    } else {
      audioEngine.pause();
    }
  }

  function playNextTrack() {
    if (!currentQueue.length) return;
    if (isShuffle) {
      const randIdx = Math.floor(Math.random() * currentQueue.length);
      playTrackAtIndex(randIdx);
      return;
    }
    const nextIdx = (currentIndex + 1) % currentQueue.length;
    playTrackAtIndex(nextIdx);
  }

  function playPrevTrack() {
    if (!currentQueue.length) return;
    if (audioEngine.currentTime > 3) {
      audioEngine.currentTime = 0;
      return;
    }
    const prevIdx = (currentIndex - 1 + currentQueue.length) % currentQueue.length;
    playTrackAtIndex(prevIdx);
  }

  async function loadCatalog(query, displayTitle, eyebrowText = 'PLAYLIST OFICIAL SPOTIFY') {
    try {
      if (playlistTitle) playlistTitle.textContent = displayTitle || `Resultados para "${query}"`;
      if (playlistEyebrow) playlistEyebrow.textContent = eyebrowText;
      if (trackCounter) trackCounter.textContent = 'Buscando músicas na iTunes API...';

      const songs = await fetchItunesSongs(query, 30);
      if (songs.length > 0) {
        currentQueue = songs;
        currentIndex = 0;
        renderRecentGrid(songs);
        renderTrackTable(songs);
        renderAlbumsAndArtists(songs);

        // Prepara a primeira faixa no player inferior
        if (!audioEngine.src) {
          const first = songs[0];
          if (nowCover) nowCover.src = first.artworkHd;
          if (nowTitle) nowTitle.textContent = first.trackName;
          if (nowArtist) nowArtist.textContent = `${first.artistName} • ${first.collectionName}`;
          audioEngine.src = first.previewUrl;
          updateNowPlayingLikeUI();
        }
      } else if (trackCounter) {
        trackCounter.textContent = 'Nenhuma faixa encontrada para esta busca.';
      }
    } catch (err) {
      if (trackCounter) trackCounter.textContent = 'Erro de conexão com a API de áudio.';
    }
  }

  // EVENTOS DO ELEMENTO <AUDIO>
  audioEngine.addEventListener('play', () => {
    if (playPauseBtn) playPauseBtn.textContent = '⏸';
    if (eqIndicator) eqIndicator.classList.add('playing');
    renderTrackTable(currentQueue);
  });

  audioEngine.addEventListener('pause', () => {
    if (playPauseBtn) playPauseBtn.textContent = '▶';
    if (eqIndicator) eqIndicator.classList.remove('playing');
    renderTrackTable(currentQueue);
  });

  audioEngine.addEventListener('timeupdate', () => {
    const cur = audioEngine.currentTime || 0;
    const dur = audioEngine.duration || 30;
    if (currentTimeEl) currentTimeEl.textContent = formatSeconds(cur);
    if (durationEl) durationEl.textContent = formatSeconds(dur);
    if (seekBar && dur > 0) {
      seekBar.value = String(((cur / dur) * 100).toFixed(1));
    }
  });

  audioEngine.addEventListener('ended', () => {
    if (isRepeat) {
      audioEngine.currentTime = 0;
      audioEngine.play().catch(() => {});
    } else {
      playNextTrack();
    }
  });

  if (seekBar) {
    seekBar.addEventListener('input', () => {
      const dur = audioEngine.duration || 30;
      audioEngine.currentTime = (Number(seekBar.value) / 100) * dur;
    });
  }

  if (volumeBar) {
    audioEngine.volume = Number(volumeBar.value || 0.85);
    volumeBar.addEventListener('input', () => {
      audioEngine.volume = Number(volumeBar.value);
      audioEngine.muted = audioEngine.volume === 0;
      if (muteBtn) muteBtn.textContent = audioEngine.muted ? '🔇' : '🔊';
    });
  }

  if (muteBtn) {
    muteBtn.addEventListener('click', () => {
      audioEngine.muted = !audioEngine.muted;
      muteBtn.textContent = audioEngine.muted ? '🔇' : '🔊';
    });
  }

  if (playPauseBtn) playPauseBtn.addEventListener('click', togglePlayPause);
  if (nextBtn) nextBtn.addEventListener('click', playNextTrack);
  if (prevBtn) prevBtn.addEventListener('click', playPrevTrack);

  if (shuffleBtn) {
    shuffleBtn.addEventListener('click', () => {
      isShuffle = !isShuffle;
      shuffleBtn.classList.toggle('active', isShuffle);
    });
  }

  if (repeatBtn) {
    repeatBtn.addEventListener('click', () => {
      isRepeat = !isRepeat;
      repeatBtn.classList.toggle('active', isRepeat);
    });
  }

  if (nowLikeBtn) {
    nowLikeBtn.addEventListener('click', () => {
      if (currentQueue[currentIndex]) {
        toggleLikeTrack(currentQueue[currentIndex]);
      }
    });
  }

  // Busca em tempo real de qualquer cantor ou música do mundo
  if (searchInput) {
    searchInput.addEventListener('input', () => {
      const val = searchInput.value.trim();
      if (clearSearchBtn) clearSearchBtn.classList.toggle('hidden', !val);
      if (searchDebounce) clearTimeout(searchDebounce);
      if (!val) return;
      searchDebounce = setTimeout(() => {
        loadCatalog(val, `Resultados para "${val}"`, 'BUSCA EM TEMPO REAL • ITUNES MUSIC API');
      }, 320);
    });
  }

  if (clearSearchBtn && searchInput) {
    clearSearchBtn.addEventListener('click', () => {
      searchInput.value = '';
      clearSearchBtn.classList.add('hidden');
      loadCatalog('Matue Veigh KayBlack Trap Brasil', 'Trap & Phonk Brasil');
    });
  }

  // Playlists da Sidebar
  document.querySelectorAll('.sp-playlist-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.sp-playlist-btn').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      const q = btn.getAttribute('data-query') || 'Top Brasil Hits';
      const title = btn.getAttribute('data-title') || 'Playlist';
      loadCatalog(q, title, 'PLAYLIST CRIADA • ÁUDIO REAL');
    });
  });

  // Botão Músicas Curtidas
  const likedBtn = document.getElementById('spLikedSongsBtn');
  if (likedBtn) {
    likedBtn.addEventListener('click', () => {
      if (likedTracks.length === 0) {
        if (playlistTitle) playlistTitle.textContent = 'Músicas Curtidas (Clique no ♥ em qualquer faixa para salvar)';
        return;
      }
      currentQueue = [...likedTracks];
      currentIndex = 0;
      if (playlistEyebrow) playlistEyebrow.textContent = 'SUA COLEÇÃO PESSOAL • LOCALSTORAGE';
      if (playlistTitle) playlistTitle.textContent = `Músicas Curtidas (${likedTracks.length})`;
      renderTrackTable(currentQueue);
    });
  }

  // Chips Rápidos de Gênero
  document.querySelectorAll('.sp-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      document.querySelectorAll('.sp-chip').forEach((c) => c.classList.remove('active'));
      chip.classList.add('active');
      const q = chip.getAttribute('data-q') || 'Top Brasil';
      loadCatalog(q, chip.textContent, 'FILTRO DE GÊNERO • TEMPO REAL');
    });
  });

  const navSearchBtn = document.getElementById('navSearchBtn');
  if (navSearchBtn && searchInput) {
    navSearchBtn.addEventListener('click', () => {
      searchInput.focus();
    });
  }

  // Inicialização
  updateGreeting();
  saveLikedTracks();
  loadCatalog('Matue Veigh KayBlack Trap Brasil', 'Trap & Phonk Brasil — Tocando Agora');
})();
