import type { SpatialAudioConstraints } from '../types/harness';

let activeCtx: AudioContext | null = null;
let stopTimer: number | null = null;

export function stopSpatialPreview(): void {
  if (stopTimer !== null) {
    window.clearTimeout(stopTimer);
    stopTimer = null;
  }
  if (activeCtx) {
    activeCtx.close().catch(() => {});
    activeCtx = null;
  }
}

function createImpulseResponse(
  ctx: AudioContext,
  rt60Seconds: number
): AudioBuffer {
  const sampleRate = ctx.sampleRate;
  const clampedRt60 = Math.max(0.25, Math.min(5.0, rt60Seconds));
  const length = Math.floor(sampleRate * clampedRt60);
  const impulse = ctx.createBuffer(2, length, sampleRate);

  for (let channel = 0; channel < 2; channel++) {
    const data = impulse.getChannelData(channel);
    for (let i = 0; i < length; i++) {
      const t = i / length;
      // Exponential decay (-60 dB at t=1)
      const decay = Math.pow(10, -3 * t);
      data[i] = (Math.random() * 2 - 1) * decay * 0.45;
    }
  }
  return impulse;
}

/**
 * Auditions a style harness's Spatial Audio constraints using Web Audio API:
 * - Synthesizes a gentle acoustic chime & ambient noise burst
 * - Shapes spectral tilt per eqProfile
 * - Passes through a convolution reverb matching the harness's target RT60
 * - Pans gently across the stereo field to illustrate spatialization
 */
export function playSpatialPreview(
  rules: SpatialAudioConstraints,
  onComplete?: () => void
): boolean {
  stopSpatialPreview();

  const AudioCtx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext })
      .webkitAudioContext;
  if (!AudioCtx) {
    onComplete?.();
    return false;
  }

  try {
    const ctx = new AudioCtx();
    activeCtx = ctx;

    const targetRt60 = Number(((rules.rt60Min + rules.rt60Max) / 2).toFixed(2));
    const now = ctx.currentTime;
    const totalDuration = Math.min(4.2, Math.max(2.0, targetRt60 + 0.9));

    // Master gain scaled softly according to LUFS target
    const masterGain = ctx.createGain();
    const lufsFactor = Math.max(0.15, Math.min(0.45, (rules.targetLufs + 32) / 40));
    masterGain.gain.setValueAtTime(0.001, now);
    masterGain.gain.exponentialRampToValueAtTime(lufsFactor, now + 0.08);
    masterGain.gain.setValueAtTime(lufsFactor, now + totalDuration - 0.5);
    masterGain.gain.exponentialRampToValueAtTime(0.0008, now + totalDuration);

    // Spectral EQ matching harness eqProfile
    const eqFilter = ctx.createBiquadFilter();
    switch (rules.eqProfile) {
      case '温暖中频':
        eqFilter.type = 'lowpass';
        eqFilter.frequency.value = 2600;
        eqFilter.Q.value = 0.8;
        break;
      case '低频滚降':
        eqFilter.type = 'highpass';
        eqFilter.frequency.value = 260;
        break;
      case '空气感高频':
        eqFilter.type = 'highshelf';
        eqFilter.frequency.value = 3200;
        eqFilter.gain.value = 6;
        break;
      case '暗沉电影低切':
        eqFilter.type = 'lowpass';
        eqFilter.frequency.value = 1350;
        eqFilter.Q.value = 1.1;
        break;
      default:
        eqFilter.type = 'peaking';
        eqFilter.frequency.value = 1200;
        eqFilter.gain.value = 1.5;
    }

    // Spatial stereo panner sweep
    const panner = ctx.createStereoPanner();
    const sweepSpan =
      rules.attenuationCurve === '线性近场聚焦' ? 0.35 : 0.78;
    panner.pan.setValueAtTime(-sweepSpan, now);
    panner.pan.linearRampToValueAtTime(sweepSpan, now + totalDuration * 0.65);
    panner.pan.linearRampToValueAtTime(0, now + totalDuration);

    // Convolver reverb tuned to RT60
    const convolver = ctx.createConvolver();
    convolver.buffer = createImpulseResponse(ctx, targetRt60);

    const dryGain = ctx.createGain();
    const wetGain = ctx.createGain();
    dryGain.gain.value = targetRt60 > 2.0 ? 0.45 : 0.72;
    wetGain.gain.value = targetRt60 > 2.0 ? 0.85 : 0.48;

    // Gentle acoustic harmonic triad pulse (studio reference tone)
    const freqs =
      rules.eqProfile === '暗沉电影低切'
        ? [146.83, 220.0, 293.66]
        : [261.63, 392.0, 523.25];

    freqs.forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      const env = ctx.createGain();
      osc.type = idx === 0 ? 'sine' : 'triangle';
      osc.frequency.setValueAtTime(freq, now + idx * 0.14);

      env.gain.setValueAtTime(0.0001, now + idx * 0.14);
      env.gain.exponentialRampToValueAtTime(0.22 / (idx + 1), now + idx * 0.14 + 0.04);
      env.gain.exponentialRampToValueAtTime(0.0005, now + idx * 0.14 + 0.65);

      osc.connect(env);
      env.connect(eqFilter);
      osc.start(now + idx * 0.14);
      osc.stop(now + idx * 0.14 + 0.75);
    });

    eqFilter.connect(dryGain);
    eqFilter.connect(convolver);
    convolver.connect(wetGain);

    dryGain.connect(panner);
    wetGain.connect(panner);
    panner.connect(masterGain);
    masterGain.connect(ctx.destination);

    stopTimer = window.setTimeout(() => {
      stopSpatialPreview();
      onComplete?.();
    }, totalDuration * 1000 + 80);

    return true;
  } catch {
    stopSpatialPreview();
    onComplete?.();
    return false;
  }
}
