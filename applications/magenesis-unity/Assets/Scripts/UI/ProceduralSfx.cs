using System;
using UnityEngine;
using Magenesis.Core;

namespace Magenesis.UI
{
    public enum MusicMood { Explore, Combat, Boss }

    /// <summary>
    /// Synthesizes a lush dark-fantasy procedural ambient soundtrack (Explore / Combat / Boss)
    /// plus bespoke per-element spell SFX, dice clatter, forge anvil, and coin chimes.
    /// 100% original procedural PCM — zero external provenance risk.
    /// </summary>
    public class ProceduralSfx : MonoBehaviour
    {
        public static ProceduralSfx Instance { get; private set; }
        public bool Muted
        {
            get => _muted;
            set
            {
                _muted = value;
                if (_musicSource != null) _musicSource.mute = value;
            }
        }
        private bool _muted;

        private AudioSource _sfxSource;
        private AudioSource _musicSource;
        private MusicMood _currentMood = (MusicMood)(-1);

        private AudioClip _musicExplore;
        private AudioClip _musicCombat;
        private AudioClip _musicBoss;

        private AudioClip _cardHover;
        private AudioClip _dieSocket;
        private AudioClip _diceClatter;
        private AudioClip _fireCast;
        private AudioClip _frostCast;
        private AudioClip _verdureCast;
        private AudioClip _voidCast;
        private AudioClip _radianceCast;
        private AudioClip _impact;
        private AudioClip _surge;
        private AudioClip _shatter;
        private AudioClip _anomaly;
        private AudioClip _lawSealed;
        private AudioClip _anvil;
        private AudioClip _coins;

        private void Awake()
        {
            Instance = this;
            _sfxSource = gameObject.AddComponent<AudioSource>();
            _sfxSource.playOnAwake = false;
            _sfxSource.volume = 0.62f;

            _musicSource = gameObject.AddComponent<AudioSource>();
            _musicSource.playOnAwake = false;
            _musicSource.loop = true;
            _musicSource.volume = 0.24f;

            // Tactile SFX
            _cardHover = MakeSweep("CardHover", 0.055f, 440f, 660f, 0.14f, 0f);
            _dieSocket = MakeChime("DieSocket", new[] { 587.33f, 880f }, 0.12f, 0.28f);
            _diceClatter = MakeDiceClatter();
            _fireCast = MakeSweep("FireCast", 0.28f, 160f, 420f, 0.36f, 0.55f);
            _frostCast = MakeChime("FrostCast", new[] { 1046.5f, 1318.5f, 1568f }, 0.26f, 0.28f);
            _verdureCast = MakeSweep("VerdureCast", 0.22f, 260f, 540f, 0.28f, 0.18f);
            _voidCast = MakeSweep("VoidCast", 0.34f, 210f, 58f, 0.42f, 0.25f);
            _radianceCast = MakeChime("RadianceCast", new[] { 523.25f, 659.25f, 987.77f }, 0.36f, 0.32f);
            _impact = MakeImpact("Impact", 0.24f, 140f, 48f, 0.44f);
            _surge = MakeChime("Surge", new[] { 523.25f, 659.25f, 783.99f, 1046.5f, 1318.5f }, 0.48f, 0.38f);
            _shatter = MakeImpact("Shatter", 0.34f, 1180f, 220f, 0.40f);
            _anomaly = MakeChime("Anomaly", new[] { 415.3f, 622.25f, 932.33f }, 0.40f, 0.30f);
            _lawSealed = MakeChime("LawSealed", new[] { 392f, 493.88f, 587.33f, 783.99f, 1174.66f }, 0.65f, 0.40f);
            _anvil = MakeChime("Anvil", new[] { 987.77f, 1480f, 2217f }, 0.38f, 0.34f);
            _coins = MakeChime("Coins", new[] { 1760f, 2349.3f, 2637f }, 0.22f, 0.28f);

            // Lush looping procedural soundtracks (8-second seamless loops)
            _musicExplore = MakeAmbientLoop("ExploreTheme", 8.0f,
                new[] { 146.83f, 220.00f, 261.63f, 329.63f }, // D Dorian pad
                new[] { 293.66f, 349.23f, 440.00f, 523.25f, 587.33f, 523.25f, 440.00f, 329.63f },
                pulse: false);
            _musicCombat = MakeAmbientLoop("CombatTheme", 8.0f,
                new[] { 110.00f, 164.81f, 220.00f, 261.63f }, // A Minor tension
                new[] { 220.00f, 261.63f, 329.63f, 392.00f, 440.00f, 392.00f, 329.63f, 293.66f },
                pulse: true);
            _musicBoss = MakeAmbientLoop("BossTheme", 8.0f,
                new[] { 98.00f, 146.83f, 196.00f, 233.08f }, // G Minor grand boss
                new[] { 196.00f, 233.08f, 293.66f, 349.23f, 392.00f, 466.16f, 392.00f, 293.66f },
                pulse: true);

            SetMusicMood(MusicMood.Explore);
        }

        public void SetMusicMood(MusicMood mood)
        {
            if (_currentMood == mood || _musicSource == null) return;
            _currentMood = mood;
            _musicSource.clip = mood == MusicMood.Boss ? _musicBoss : (mood == MusicMood.Combat ? _musicCombat : _musicExplore);
            _musicSource.volume = mood == MusicMood.Boss ? 0.28f : (mood == MusicMood.Combat ? 0.24f : 0.20f);
            _musicSource.Play();
        }

        public void PlayHover() => Play(_cardHover, 0.35f);
        public void PlaySocket() => Play(_dieSocket, 0.72f);
        public void PlayDiceClatter() => Play(_diceClatter, 0.85f);
        public void PlayImpact() => Play(_impact, 0.85f);
        public void PlaySurge() => Play(_surge, 0.92f);
        public void PlayShatter() => Play(_shatter, 0.90f);
        public void PlayAnomaly() => Play(_anomaly, 0.80f);
        public void PlayLawSealed() => Play(_lawSealed, 0.95f);
        public void PlayAnvil() => Play(_anvil, 0.82f);
        public void PlayCoins() => Play(_coins, 0.80f);

        public void PlayCastElement(Element e)
        {
            switch (e)
            {
                case Element.Fire: Play(_fireCast, 0.85f); break;
                case Element.Frost: Play(_frostCast, 0.85f); break;
                case Element.Verdure: Play(_verdureCast, 0.82f); break;
                case Element.Void: Play(_voidCast, 0.88f); break;
                case Element.Radiance: Play(_radianceCast, 0.85f); break;
                default: Play(_fireCast, 0.75f); break;
            }
        }

        private void Play(AudioClip clip, float scale)
        {
            if (_muted || clip == null || _sfxSource == null) return;
            _sfxSource.PlayOneShot(clip, scale);
        }

        private static AudioClip MakeAmbientLoop(string name, float dur, float[] padNotes, float[] arpNotes, bool pulse)
        {
            const int sr = 22050;
            int count = (int)(sr * dur);
            var data = new float[count];
            float stepDur = dur / arpNotes.Length;

            for (int i = 0; i < count; i++)
            {
                float t = i / (float)sr;
                // Smooth warm pad
                float pad = 0f;
                for (int p = 0; p < padNotes.Length; p++)
                {
                    float lfo = 0.85f + 0.15f * Mathf.Sin(2f * Mathf.PI * (0.25f + p * 0.125f) * t);
                    pad += Mathf.Sin(2f * Mathf.PI * padNotes[p] * t) * lfo;
                }
                pad = (pad / padNotes.Length) * 0.24f;

                // Delicate harp/celesta arpeggio
                int step = Mathf.Min(arpNotes.Length - 1, (int)(t / stepDur));
                float lt = t - step * stepDur;
                float env = Mathf.Exp(-lt * 3.8f) * Mathf.Clamp01(lt * 60f);
                float f = arpNotes[step];
                float harp = (Mathf.Sin(2f * Mathf.PI * f * lt) + 0.28f * Mathf.Sin(4f * Mathf.PI * f * lt)) * env * 0.18f;

                // Subtle bass heartbeat in combat/boss
                float drum = 0f;
                if (pulse)
                {
                    float beat = t % 0.5f;
                    float dEnv = Mathf.Exp(-beat * 14f);
                    drum = Mathf.Sin(2f * Mathf.PI * Mathf.Lerp(82f, 44f, beat * 2f) * beat) * dEnv * 0.22f;
                }

                // Loop boundary crossfade safety (15ms)
                float edge = Mathf.Clamp01(Mathf.Min(t, dur - t) / 0.02f);
                data[i] = Mathf.Clamp((pad + harp + drum) * edge, -0.95f, 0.95f);
            }

            var clip = AudioClip.Create(name, count, 1, sr, false);
            clip.SetData(data, 0);
            return clip;
        }

        private static AudioClip MakeSweep(string name, float dur, float f0, float f1, float gain, float noiseMix)
        {
            const int sr = 22050;
            int count = Mathf.Max(1, (int)(sr * dur));
            var data = new float[count];
            var rng = new System.Random(name.GetHashCode());
            float phase = 0f;
            for (int i = 0; i < count; i++)
            {
                float t = i / (float)count;
                float env = Mathf.Sin(t * Mathf.PI) * (1f - t * 0.3f);
                float freq = Mathf.Lerp(f0, f1, t);
                phase += 2f * Mathf.PI * freq / sr;
                float s = Mathf.Sin(phase) * (1f - noiseMix) + ((float)rng.NextDouble() * 2f - 1f) * noiseMix;
                data[i] = s * env * gain;
            }
            var clip = AudioClip.Create(name, count, 1, sr, false);
            clip.SetData(data, 0);
            return clip;
        }

        private static AudioClip MakeImpact(string name, float dur, float f0, float f1, float gain)
        {
            const int sr = 22050;
            int count = Mathf.Max(1, (int)(sr * dur));
            var data = new float[count];
            var rng = new System.Random(name.GetHashCode());
            float phase = 0f;
            for (int i = 0; i < count; i++)
            {
                float t = i / (float)count;
                float env = Mathf.Pow(1f - t, 2.1f);
                float freq = Mathf.Lerp(f0, f1, Mathf.Sqrt(t));
                phase += 2f * Mathf.PI * freq / sr;
                float noise = ((float)rng.NextDouble() * 2f - 1f) * Mathf.Pow(1f - t, 3.0f);
                data[i] = (Mathf.Sin(phase) * 0.58f + noise * 0.55f) * env * gain;
            }
            var clip = AudioClip.Create(name, count, 1, sr, false);
            clip.SetData(data, 0);
            return clip;
        }

        private static AudioClip MakeChime(string name, float[] notes, float dur, float gain)
        {
            const int sr = 22050;
            int count = Mathf.Max(1, (int)(sr * dur));
            var data = new float[count];
            for (int i = 0; i < count; i++)
            {
                float t = i / (float)sr;
                float sum = 0f;
                for (int n = 0; n < notes.Length; n++)
                {
                    float start = n * 0.052f;
                    if (t < start) continue;
                    float lt = t - start;
                    float env = Mathf.Exp(-lt * 6.8f);
                    sum += (Mathf.Sin(2f * Mathf.PI * notes[n] * lt) + 0.35f * Mathf.Sin(4f * Mathf.PI * notes[n] * lt)) * env;
                }
                data[i] = Mathf.Clamp(sum / notes.Length * gain * 1.45f, -1f, 1f);
            }
            var clip = AudioClip.Create(name, count, 1, sr, false);
            clip.SetData(data, 0);
            return clip;
        }

        private static AudioClip MakeDiceClatter()
        {
            const int sr = 22050;
            float dur = 0.34f;
            int count = (int)(sr * dur);
            var data = new float[count];
            var rng = new System.Random(1337);
            float[] hits = { 0.00f, 0.06f, 0.13f, 0.21f, 0.27f };
            float[] freqs = { 1280f, 1520f, 1180f, 1660f, 1420f };
            for (int i = 0; i < count; i++)
            {
                float t = i / (float)sr;
                float sum = 0f;
                for (int h = 0; h < hits.Length; h++)
                {
                    float lt = t - hits[h];
                    if (lt < 0f || lt > 0.05f) continue;
                    float env = Mathf.Exp(-lt * 70f);
                    float click = Mathf.Sin(2f * Mathf.PI * freqs[h] * lt) * 0.65f + ((float)rng.NextDouble() * 2f - 1f) * 0.35f;
                    sum += click * env;
                }
                data[i] = Mathf.Clamp(sum * 0.38f, -1f, 1f);
            }
            var clip = AudioClip.Create("DiceClatter", count, 1, sr, false);
            clip.SetData(data, 0);
            return clip;
        }
    }
}
