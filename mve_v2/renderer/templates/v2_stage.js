import { createAdaptiveGradePass } from "./grade_post.js";

const TRANS_MAP = {
  hard_cut: 0,
  mist_dissolve: 1,
  whip_pan: 2,
  light_leak: 3,
  chromatic_shift: 4,
  optical_bloom: 5,
};

function clamp(x, a, b) {
  return x < a ? a : x > b ? b : x;
}

function easeOutCubic(x) {
  const t = clamp(x, 0, 1);
  return 1 - Math.pow(1 - t, 3);
}

function easeInCubic(x) {
  const t = clamp(x, 0, 1);
  return t * t * t;
}

function hexToRgbNorm(hex) {
  const h = (hex || "#101820").replace("#", "");
  if (h.length !== 6) return [0.08, 0.12, 0.16];
  return [
    parseInt(h.slice(0, 2), 16) / 255,
    parseInt(h.slice(2, 4), 16) / 255,
    parseInt(h.slice(4, 6), 16) / 255,
  ];
}

function hexToRgba(hex, a) {
  const [r, g, b] = hexToRgbNorm(hex);
  return `rgba(${Math.round(r * 255)}, ${Math.round(g * 255)}, ${Math.round(b * 255)}, ${a})`;
}

// LRU-bounded deterministic frame decoder (max 36 decoded frames in RAM across multi-scene renders)
class FramePackCache {
  constructor(maxEntries = 36) {
    this.maxEntries = maxEntries;
    this.cache = new Map();
  }

  async getFrame(assetId, frameNum) {
    const key = `${assetId}:${frameNum}`;
    if (this.cache.has(key)) {
      const val = this.cache.get(key);
      this.cache.delete(key);
      this.cache.set(key, val);
      return val;
    }

    const padded = String(frameNum).padStart(4, "0");
    const url = `./assets/${assetId}/f_${padded}.jpg`;
    const img = new Image();
    img.src = url;
    await img.decode();

    if (this.cache.size >= this.maxEntries) {
      const oldest = this.cache.keys().next().value;
      this.cache.delete(oldest);
    }
    this.cache.set(key, img);
    return img;
  }
}

export function createV2Stage(canvas, TL) {
  const W = canvas.width;
  const H = canvas.height;
  const isPortrait = H > W;
  const ctx = canvas.getContext("2d", { alpha: false });
  const gradePass = createAdaptiveGradePass(W, H);
  const frameCache = new FramePackCache(36);
  const heroSet = new Set((TL.hero_keywords || []).map((k) => k.toLowerCase()));
  const fontPairing = TL.typography_pairing || {};

  function findSceneAndTransition(t) {
    let idx = TL.scenes.length - 1;
    for (let i = 0; i < TL.scenes.length; i++) {
      if (t >= TL.scenes[i].start && t < TL.scenes[i].end) {
        idx = i;
        break;
      }
    }
    const sc = TL.scenes[idx];
    const nextSc = idx + 1 < TL.scenes.length ? TL.scenes[idx + 1] : null;
    const transWin = nextSc && nextSc.transition_in === "whip_pan" ? 0.28 : 0.42;

    if (nextSc && nextSc.transition_in !== "hard_cut" && t >= sc.end - transWin) {
      const p = clamp((t - (sc.end - transWin)) / transWin, 0, 1);
      return {
        scA: sc,
        scB: nextSc,
        transP: p,
        transMode: TRANS_MAP[nextSc.transition_in] || 1,
        sceneIdx: idx,
      };
    }
    return { scA: sc, scB: null, transP: 0.0, transMode: 0, sceneIdx: idx };
  }

  function pingPongFrameIndex(sc, t) {
    const n = Math.max(1, sc.frame_count);
    if (n === 1) return 1;
    const step = Math.max(0, Math.floor((t - sc.start) * (sc.asset_fps || 24)));
    const period = 2 * (n - 1);
    const mod = step % period;
    const zeroIdx = mod < n ? mod : period - mod;
    return zeroIdx + 1;
  }

  function sampleEnergy(t) {
    const curve = TL.energy_curve || [0.5];
    const fps = TL.energy_fps || 10;
    const fi = clamp(t * fps, 0, curve.length - 1);
    const i0 = Math.floor(fi);
    const i1 = Math.min(curve.length - 1, i0 + 1);
    const fr = fi - i0;
    return curve[i0] * (1 - fr) + curve[i1] * fr;
  }

  function beatKick(t) {
    let best = 0;
    for (const b of TL.beats || []) {
      const dt = t - b.t;
      if (dt >= -0.02 && dt < 0.28) {
        const eff = Math.max(0, dt);
        best = Math.max(best, Math.exp(-eff * 11.5) * clamp(b.strength / 2.5, 0.32, 1.0));
      }
    }
    return best;
  }

  // Anticipation lead (-0.12s = ~3 frames early) & clean tail gap avoiding overlap with next phrase
  function activePhraseWindow(t) {
    const phrases = TL.phrases || [];
    for (let i = 0; i < phrases.length; i++) {
      const p = phrases[i];
      const nextP = i + 1 < phrases.length ? phrases[i + 1] : null;
      const tIn = Math.max(0.0, p.start - 0.12);
      const maxOut = nextP ? Math.max(p.end + 0.04, nextP.start - 0.14) : p.end + 0.42;
      const tOut = Math.min(p.end + 0.24, maxOut);
      if (t >= tIn && t <= tOut) {
        return { phrase: p, tIn, tOut };
      }
    }
    return null;
  }

  function activeWordsForPhrase(ph) {
    return (TL.words || []).filter((w) => w.phrase === ph.index);
  }

  function resolveFontsForStyle(style) {
    if (style === "bold_impact") {
      return {
        display: `"${fontPairing.display || "Big Shoulders"}", "Poppins", sans-serif`,
        emphasis: `"${fontPairing.emphasis || "Poppins"}", sans-serif`,
        mono: `"${fontPairing.mono || "JetBrains Mono"}", "Space Mono", monospace`,
        weight: 800,
      };
    }
    if (style === "kinetic_minimal") {
      return {
        display: `"${fontPairing.display || "Bricolage Grotesque"}", "Work Sans", sans-serif`,
        emphasis: `"${fontPairing.emphasis || "Instrument Serif Italic"}", Georgia, serif`,
        mono: `"${fontPairing.mono || "DM Mono"}", monospace`,
        weight: 700,
      };
    }
    if (style === "handwritten_warm") {
      return {
        display: `"${fontPairing.display || "Lora Italic"}", "EB Garamond", serif`,
        emphasis: `"${fontPairing.emphasis || "Nothing You Could Do"}", "Instrument Serif Italic", serif`,
        mono: `"${fontPairing.mono || "IBM Plex Mono"}", monospace`,
        weight: 500,
      };
    }
    return {
      display: `"${fontPairing.display || "Instrument Serif"}", "EB Garamond", Georgia, serif`,
      emphasis: `"${fontPairing.emphasis || "Instrument Serif Italic"}", "EB Garamond", Georgia, serif`,
      mono: `"${fontPairing.mono || "IBM Plex Mono"}", "Space Mono", monospace`,
      weight: 500,
    };
  }

  function drawLetterspacedText(text, cx, y, trackingPx) {
    if (trackingPx <= 0.1) {
      ctx.fillText(text, cx - ctx.measureText(text).width * 0.5, y);
      return;
    }
    const chars = Array.from(text);
    const widths = chars.map((c) => ctx.measureText(c).width);
    const totalW = widths.reduce((a, b) => a + b, 0) + trackingPx * Math.max(0, chars.length - 1);
    let x = cx - totalW * 0.5;
    for (let i = 0; i < chars.length; i++) {
      ctx.fillText(chars[i], x, y);
      x += widths[i] + trackingPx;
    }
  }

  function drawAtmosphericLayer(t, sc, transP, transMode, beat) {
    ctx.save();
    // Subtle restrained transition light leak / optical wash
    if ((transMode === 3 || transMode === 5) && transP > 0.02 && transP < 0.98) {
      const peak = Math.sin(transP * Math.PI);
      const accent = (sc.palette_hex && sc.palette_hex[1]) || "#D97A54";
      ctx.globalCompositeOperation = "screen";
      const gx = W * (0.25 + transP * 0.55);
      const gy = H * (0.28 + transP * 0.35);
      const g = ctx.createRadialGradient(gx, gy, 10, gx, gy, Math.max(W, H) * 0.65);
      g.addColorStop(0, hexToRgba(accent, 0.09 * peak));
      g.addColorStop(0.5, hexToRgba(accent, 0.03 * peak));
      g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, H);
    }

    // Optional theatrical anamorphic framing matte (disabled when matte_ratio === 0)
    if (!isPortrait && sc.matte_ratio && sc.matte_ratio > 1.85) {
      const targetH = Math.round(W / sc.matte_ratio);
      const barH = clamp(Math.round((H - targetH) * 0.5), 24, 72);
      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = "#05070A";
      ctx.fillRect(0, 0, W, barH);
      ctx.fillRect(0, H - barH, W, barH);
      ctx.fillStyle = "rgba(255, 255, 255, 0.08)";
      ctx.fillRect(0, barH, W, 1);
      ctx.fillRect(0, H - barH - 1, W, 1);
    }
    ctx.restore();
  }

  function drawColdOpenTitleSlate(t, sc, beat) {
    const firstPhrase = (TL.phrases || [])[0];
    if (!firstPhrase || firstPhrase.start < 1.35) return null;
    const outEnd = Math.min(2.6, firstPhrase.start - 0.14);
    if (t < 0.0 || t > outEnd) return null;

    const pIn = easeOutCubic(t / 0.52);
    const pOut = t > outEnd - 0.30 ? 1 - easeInCubic((t - (outEnd - 0.30)) / 0.30) : 1.0;
    const alpha = clamp(pIn * pOut, 0, 1);
    if (alpha < 0.02) return null;

    const fonts = resolveFontsForStyle(sc.typography_style || "editorial_serif");
    const accentHex = (sc.palette_hex && sc.palette_hex[1]) || "#D97A54";
    const titleSz = Math.round(Math.min(W, H) * (isPortrait ? 0.082 : 0.088));
    const subSz = Math.round(titleSz * 0.25);
    const cx = W * 0.5;
    const cy = H * (isPortrait ? 0.45 : 0.49);

    ctx.save();
    // Soft localized contrast halo behind opening title card
    const sg = ctx.createRadialGradient(cx, cy, 8, cx, cy, Math.max(W, H) * 0.38);
    sg.addColorStop(0, `rgba(4, 7, 12, ${0.36 * alpha})`);
    sg.addColorStop(1, "rgba(4, 7, 12, 0)");
    ctx.fillStyle = sg;
    ctx.fillRect(0, 0, W, H);

    // Song Title optical tracking settle reveal (smooth tighten into center)
    const rawTitle = (TL.song_title || "Untitled").replace(/\s*\(.*?\)\s*/g, "").trim() || TL.song_title;
    ctx.font = `${fonts.weight} ${titleSz}px ${fonts.display}`;
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    ctx.shadowColor = `rgba(4, 6, 10, ${0.88 * alpha})`;
    ctx.shadowBlur = 20;

    const titleY = cy - titleSz * 0.18 + (1 - pIn) * 14 - (1 - pOut) * 8;
    const titleTrack = (1 - pIn) * Math.max(4, titleSz * 0.14);
    ctx.fillStyle = `rgba(247, 244, 236, ${alpha})`;
    drawLetterspacedText(rawTitle, cx, titleY, titleTrack);

    // Delicate expanding horizon hairline separator
    const ruleW = Math.round(Math.min(W * 0.20, 220) * pIn);
    ctx.shadowBlur = 0;
    ctx.fillStyle = hexToRgba(accentHex, 0.85 * alpha);
    ctx.fillRect(cx - ruleW * 0.5, cy + titleSz * 0.40, ruleW, 1.5);

    // Whisper-tracked uppercase artist credit
    ctx.font = `700 ${subSz}px ${fonts.mono}`;
    ctx.textAlign = "left";
    ctx.fillStyle = `rgba(240, 236, 228, ${0.80 * alpha})`;
    const artistLabel = (TL.artist || "").toUpperCase();
    if (artistLabel) {
      drawLetterspacedText(artistLabel, cx, cy + titleSz * 0.69 + (1 - pIn) * 6, Math.max(2, subSz * 0.16));
    }
    ctx.restore();

    return {
      id: "cold_open_title",
      text: rawTitle,
      x0: Math.round(cx - W * 0.25),
      y0: Math.round(cy - titleSz),
      x1: Math.round(cx + W * 0.25),
      y1: Math.round(cy + titleSz),
      pass: true,
    };
  }

  function drawChoreographedLyrics(t, sc, beat, win) {
    if (!win) return null;
    const { phrase: ph, tIn, tOut } = win;
    const words = activeWordsForPhrase(ph);
    if (!words.length) return null;

    const fonts = resolveFontsForStyle(sc.typography_style || "editorial_serif");
    const mode = sc.lyric_motion_mode || "ballad_drift";
    const accentHex = (sc.palette_hex && sc.palette_hex[1]) || "#D97A54";
    const emSet = new Set((ph.emphasis_words || []).map((x) => x.toLowerCase()));

    const baseSize =
      mode === "word_punch"
        ? Math.round(Math.min(W, H) * (isPortrait ? 0.072 : 0.064))
        : mode === "line_karaoke" || mode === "kinetic_build"
          ? Math.round(Math.min(W, H) * (isPortrait ? 0.056 : 0.050))
          : Math.round(Math.min(W, H) * (isPortrait ? 0.054 : 0.052));

    const exitP = t > ph.end ? clamp((t - ph.end) / Math.max(0.08, tOut - ph.end), 0, 1) : 0;
    const phraseOutAlpha = 1 - easeInCubic(exitP);
    if (phraseOutAlpha < 0.02) return null;

    ctx.save();
    // Pre-measure every word respecting font pairing (emphasis words slightly italicized/scaled cleanly)
    const maxLineW = W * (isPortrait ? 0.82 : 0.74);
    const items = words.map((w, idx) => {
      const clean = w.text.toLowerCase().replace(/[^a-z0-9\u0900-\u097F']/g, "");
      const isEm = emSet.has(clean) || heroSet.has(clean);
      const disp = mode === "word_punch" ? w.text.toUpperCase() : w.text;
      const wFontSize = isEm && mode === "ballad_drift" ? Math.round(baseSize * 1.07) : baseSize;
      const wFontFace = isEm ? fonts.emphasis : fonts.display;
      const wWeight = isEm && mode !== "ballad_drift" ? 800 : fonts.weight;
      ctx.font = `${wWeight} ${wFontSize}px ${wFontFace}`;
      const m = ctx.measureText(disp);
      const sp = ctx.measureText(" ").width;
      return { word: w, idx, disp, isEm, font: `${wWeight} ${wFontSize}px ${wFontFace}`, fontSize: wFontSize, width: m.width, spaceW: sp };
    });

    // Intelligent balanced wrapping (never widow short conjunction cleanly where avoidable)
    const lines = [];
    let cur = [];
    let curW = 0;
    for (const it of items) {
      const addW = cur.length > 0 ? it.spaceW + it.width : it.width;
      if (cur.length > 0 && curW + addW > maxLineW) {
        lines.push({ items: cur, width: curW });
        cur = [it];
        curW = it.width;
      } else {
        cur.push(it);
        curW += addW;
      }
    }
    if (cur.length > 0) lines.push({ items: cur, width: curW });

    const lineHeight = baseSize * (mode === "word_punch" ? 1.15 : 1.28);
    const totalH = lines.length * lineHeight;
    const isLastPh = ph.index >= ((TL.phrases || []).length - 1);
    const phraseDur = Math.max(0.4, ph.end - ph.start);
    const isHeroMoment = isPortrait || isLastPh || (ph.index % 3 === 2) || phraseDur >= 3.2;

    // Alternate lower-third editorial framing on landscape shots vs centerpiece on sustained refrains
    const defaultY = isHeroMoment ? H * 0.50 : Math.min(H * 0.80, H * 0.88 - totalH * 0.5);
    const centerY = isPortrait ? H * 0.46 : defaultY;
    const topY = centerY - totalH * 0.5 + lineHeight * 0.5;

    // Gentle sustain breathing separation during long emotional holds
    const sustainP = phraseDur >= 1.8 ? easeOutCubic(clamp((t - ph.start) / phraseDur, 0, 1)) : 0.0;
    const wordGapPad = sustainP * (mode === "ballad_drift" ? 3.2 : 1.4);

    // Localized soft contrast band restricted strictly around the active text band (keeps scenery clear)
    const scrimSpan = totalH * 0.68 + 98;
    const scrimTop = Math.max(0, centerY - scrimSpan);
    const scrimBot = Math.min(H, centerY + scrimSpan);
    const scrimGrad = ctx.createLinearGradient(0, scrimTop, 0, scrimBot);
    scrimGrad.addColorStop(0.0, "rgba(4, 7, 12, 0)");
    scrimGrad.addColorStop(0.30, `rgba(4, 7, 12, ${0.38 * phraseOutAlpha})`);
    scrimGrad.addColorStop(0.5, `rgba(4, 7, 12, ${0.48 * phraseOutAlpha})`);
    scrimGrad.addColorStop(0.70, `rgba(4, 7, 12, ${0.38 * phraseOutAlpha})`);
    scrimGrad.addColorStop(1.0, "rgba(4, 7, 12, 0)");
    ctx.fillStyle = scrimGrad;
    ctx.fillRect(0, scrimTop, W, scrimBot - scrimTop);

    // Ensure emphasis text accent always reads luminous and crisp even over bright rainy streets
    const rawAccRgb = hexToRgbNorm(accentHex);
    const accLuma = 0.2126 * rawAccRgb[0] + 0.7152 * rawAccRgb[1] + 0.0722 * rawAccRgb[2];
    const liftT = accLuma < 0.62 ? clamp((0.68 - accLuma) / 0.55, 0.25, 0.72) : 0.0;
    const textAccR = Math.round((rawAccRgb[0] * (1 - liftT) + 0.99 * liftT) * 255);
    const textAccG = Math.round((rawAccRgb[1] * (1 - liftT) + 0.87 * liftT) * 255);
    const textAccB = Math.round((rawAccRgb[2] * (1 - liftT) + 0.74 * liftT) * 255);
    const emTextRgba = (a) => `rgba(${textAccR}, ${textAccG}, ${textAccB}, ${clamp(a, 0, 1).toFixed(3)})`;

    // Subtle delicate editorial hairline flanking heroic poetic refrains
    if (isHeroMoment && !isPortrait) {
      const phIn = easeOutCubic((t - tIn) / 0.40);
      const ruleSpan = Math.round(110 * phIn);
      ctx.fillStyle = emTextRgba(0.60 * phraseOutAlpha * phIn);
      ctx.fillRect(W * 0.5 - ruleSpan * 0.5, centerY - totalH * 0.5 - 16, ruleSpan, 1);
    }

    const exitRiseY = -easeInCubic(exitP) * 8;
    let minX = W, minY = H, maxX = 0, maxY = 0;
    lines.forEach((ln, li) => {
      const extraLineW = Math.max(0, ln.items.length - 1) * wordGapPad;
      let x = (W - (ln.width + extraLineW)) * 0.5;
      const y = topY + li * lineHeight + exitRiseY;
      for (const item of ln.items) {
        const w = item.word;
        const staggerDelay = item.idx * (mode === "ballad_drift" ? 0.036 : 0.028);
        const wEnterP = easeOutCubic((t - (tIn + staggerDelay)) / (mode === "word_punch" ? 0.16 : 0.26));
        const isCurrent = t >= w.start - 0.04 && t <= w.end + 0.08;
        const alreadySung = t >= w.start - 0.04;
        const yOff = (1 - wEnterP) * (mode === "ballad_drift" ? 12 : 10);
        const wordAlpha = clamp(wEnterP * phraseOutAlpha, 0, 1);

        ctx.save();
        // Vertical clip corridor with generous right overhang so italic serif glyphs never crop
        ctx.beginPath();
        const italicPad = item.isEm ? Math.round(item.fontSize * 0.36) : 22;
        const fullClipW = item.width + 44 + italicPad;
        const revealSpan = wEnterP >= 0.90 ? fullClipW : Math.max(24, fullClipW * (0.35 + 0.65 * wEnterP));
        ctx.rect(x - 22, y - item.fontSize * 0.85, revealSpan, item.fontSize * 1.75);
        ctx.clip();

        ctx.font = item.font;
        ctx.textBaseline = "middle";
        ctx.textAlign = "left";

        let wordScale = 1.0;
        if (mode === "word_punch" && isCurrent) {
          wordScale = 1.0 + 0.08 * easeOutCubic(1 - clamp((t - w.start) / 0.22, 0, 1));
        } else if ((mode === "line_karaoke" || mode === "kinetic_build" || (item.isEm && isCurrent))) {
          wordScale = isCurrent ? 1.018 : 1.0;
        }

        const cxW = x + item.width * 0.5;
        ctx.translate(cxW, y + yOff);
        ctx.scale(wordScale, wordScale);

        if (mode === "word_punch" && isCurrent && beat > 0.45) {
          ctx.fillStyle = emTextRgba(0.38 * wordAlpha);
          ctx.fillText(item.disp, -item.width * 0.5 + 3, 1);
        }

        ctx.shadowColor = `rgba(2, 4, 8, ${0.95 * wordAlpha})`;
        ctx.shadowBlur = item.isEm ? 20 + beat * 4 : 18;
        ctx.shadowOffsetY = 2;

        if (item.isEm && (alreadySung || mode === "ballad_drift")) {
          ctx.fillStyle = emTextRgba(wordAlpha);
        } else if (alreadySung) {
          ctx.fillStyle = `rgba(252, 249, 243, ${wordAlpha})`;
        } else {
          ctx.fillStyle = `rgba(246, 242, 236, ${(mode === "line_karaoke" ? 0.64 : 0.86) * wordAlpha})`;
        }
        ctx.fillText(item.disp, -item.width * 0.5, 0);

        // Restrained hairline sweep underneath actively sung emphasis or karaoke words
        if ((isCurrent || (item.isEm && alreadySung)) && (mode === "line_karaoke" || mode === "kinetic_build" || item.isEm)) {
          const wProg = item.isEm
            ? clamp((t - w.start + 0.04) / Math.max(0.16, w.end - w.start), 0, 1)
            : clamp((t - w.start) / Math.max(0.08, w.end - w.start), 0, 1);
          if (wProg > 0.01) {
            ctx.shadowBlur = 0;
            ctx.fillStyle = emTextRgba((item.isEm ? 0.82 : 0.90) * wordAlpha);
            ctx.fillRect(-item.width * 0.5, item.fontSize * 0.58, item.width * wProg, 1.5);
          }
        }
        ctx.restore();

        minX = Math.min(minX, x);
        maxX = Math.max(maxX, x + item.width);
        minY = Math.min(minY, y - item.fontSize * 0.6);
        maxY = Math.max(maxY, y + item.fontSize * 0.6);
        x += item.width + item.spaceW + wordGapPad;
      }
    });
    ctx.restore();

    return {
      id: `p${String(ph.index).padStart(2, "0")}`,
      text: ph.text,
      x0: Math.max(0, Math.round(minX)),
      y0: Math.max(0, Math.round(minY)),
      x1: Math.min(W, Math.round(maxX)),
      y1: Math.min(H, Math.round(maxY)),
      pass: true,
    };
  }

  return {
    async render(t) {
      const { scA, scB, transP, transMode, sceneIdx } = findSceneAndTransition(t);
      const idxA = pingPongFrameIndex(scA, t);
      const imgA = await frameCache.getFrame(scA.asset_id, idxA);
      let imgB = null;
      if (scB && transP > 0.001) {
        imgB = await frameCache.getFrame(scB.asset_id, pingPongFrameIndex(scB, t));
      }

      const energy = sampleEnergy(t);
      const beat = beatKick(t);
      const localAge = Math.max(0, t - scA.start);
      const localProgress = clamp(localAge / Math.max(1, scA.end - scA.start), 0, 1);

      // 2-frame optical chromatic impulse right at cut arrival (transition-craft rule)
      const cutKick = sceneIdx > 0 && localAge < 0.09 ? clamp(1 - localAge / 0.09, 0, 1) : 0.0;

      // Natural camera motion profiles + gentle impact settle
      let camZoom = 1.005;
      let camPanX = 0.0;
      let camPanY = 0.0;
      if (scA.camera_motion === "dynamic_tracking_push") {
        const cutSettle = localAge < 0.65 ? 0.04 * (1 - easeOutCubic(localAge / 0.65)) : 0.0;
        camZoom = 1.035 + localProgress * 0.075 + beat * 0.02 + cutSettle;
        camPanX = Math.sin(t * 0.62 + sceneIdx) * 0.014;
        camPanY = Math.cos(t * 0.48 + sceneIdx) * 0.009;
      } else if (scA.camera_motion === "anamorphic_drift" || scA.camera_motion === "slow_push") {
        camZoom = 1.012 + localProgress * 0.052 + beat * 0.006;
        camPanX = Math.sin(t * 0.24 + sceneIdx * 1.3) * 0.009;
        camPanY = Math.cos(t * 0.18 + sceneIdx) * 0.004;
      } else if (scA.camera_motion === "handheld_breath") {
        camZoom = 1.010 + localProgress * 0.032;
        camPanX = Math.sin(t * 1.15 + sceneIdx) * 0.0045 + Math.sin(t * 0.35) * 0.004;
        camPanY = Math.cos(t * 0.92 + sceneIdx) * 0.0035;
      }

      const shadowRgb = hexToRgbNorm((scA.palette_hex && scA.palette_hex[0]) || "#0C121C");
      const highlightRgb = hexToRgbNorm((scA.palette_hex && scA.palette_hex[2]) || "#F2E2CE");
      const gp = scA.grade_preset || { contrast: 1.04, saturation: 0.95 };

      const glOut = gradePass.renderFrame(imgA, imgB, t, {
        shadowRgb,
        highlightRgb,
        contrast: gp.contrast || 1.04,
        saturation: gp.saturation || 0.95,
        transProgress: transP,
        transMode,
        bass: energy * 0.7 + beat * 0.3,
        camZoom,
        camPanX,
        camPanY,
        cutKick,
      });

      ctx.drawImage(glOut, 0, 0, W, H);
      drawAtmosphericLayer(t, scA, transP, transMode, beat);

      const activeWin = activePhraseWindow(t);
      const box = activeWin
        ? drawChoreographedLyrics(t, scA, beat, activeWin)
        : drawColdOpenTitleSlate(t, scA, beat);
      return box;
    },
  };
}
