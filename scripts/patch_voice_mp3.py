from pathlib import Path

root = Path("/tmp/voice-src/offline-ai-audio-studio")
main = root / "src/main.js"
html_file = root / "index.html"
css_file = root / "src/style.css"

js = main.read_text()
if "import * as lamejs from '@breezystack/lamejs';" not in js:
    js = js.replace(
        "import { Rnnoise } from '@shiguredo/rnnoise-wasm';",
        "import { Rnnoise } from '@shiguredo/rnnoise-wasm';\nimport * as lamejs from '@breezystack/lamejs';"
    )
if "function floatToMp3(" not in js:
    mp3_fn = """
function floatToMp3(samples, sampleRate, bitrate = 128) {
  const encoder = new lamejs.Mp3Encoder(1, sampleRate, bitrate);
  const blockSize = 1152;
  const chunks = [];
  for (let offset = 0; offset < samples.length; offset += blockSize) {
    const length = Math.min(blockSize, samples.length - offset);
    const pcm = new Int16Array(length);
    for (let i = 0; i < length; i++) {
      const value = Math.max(-1, Math.min(1, samples[offset + i]));
      pcm[i] = value < 0 ? value * 0x8000 : value * 0x7fff;
    }
    const encoded = encoder.encodeBuffer(pcm);
    if (encoded.length) chunks.push(new Uint8Array(encoded));
  }
  const finalChunk = encoder.flush();
  if (finalChunk.length) chunks.push(new Uint8Array(finalChunk));
  return new Blob(chunks, { type: 'audio/mpeg' });
}
"""
    js = js.replace("function floatToWav(samples, sampleRate) {", mp3_fn + "\nfunction floatToWav(samples, sampleRate) {")
if "const mp3Blob = floatToMp3(" not in js:
    js = js.replace(
        "    const blob = floatToWav(audio.audio, audio.sampling_rate || 24000);",
        "    const sampleRate = audio.sampling_rate || 24000;\n    const blob = floatToWav(audio.audio, sampleRate);\n    const mp3Blob = floatToMp3(audio.audio, sampleRate, Number($('mp3-bitrate').value));"
    )
    js = js.replace(
        "    $('voice-download').href = currentVoiceUrl;\n    $('voice-result').classList.remove('hidden');",
        "    $('voice-download').href = currentVoiceUrl;\n    if (window.currentMp3Url) URL.revokeObjectURL(window.currentMp3Url);\n    window.currentMp3Url = URL.createObjectURL(mp3Blob);\n    $('voice-mp3-download').href = window.currentMp3Url;\n    $('voice-result').classList.remove('hidden');"
    )
main.write_text(js)

html = html_file.read_text()
old_voices = '''              <option value="af_heart">Heart — US Female</option>
              <option value="af_bella">Bella — US Female</option>
              <option value="af_sarah">Sarah — US Female</option>
              <option value="am_adam">Adam — US Male</option>
              <option value="am_michael">Michael — US Male</option>
              <option value="bf_emma">Emma — UK Female</option>
              <option value="bm_george">George — UK Male</option>'''
new_voices = '''              <optgroup label="American English — Female">
                <option value="af_heart">Heart — US Female (Recommended)</option>
                <option value="af_bella">Bella — US Female</option>
                <option value="af_sarah">Sarah — US Female</option>
                <option value="af_alloy">Alloy — US Female</option>
                <option value="af_aoede">Aoede — US Female</option>
                <option value="af_jessica">Jessica — US Female</option>
                <option value="af_kore">Kore — US Female</option>
                <option value="af_nicole">Nicole — US Female</option>
                <option value="af_nova">Nova — US Female</option>
                <option value="af_river">River — US Female</option>
                <option value="af_sky">Sky — US Female</option>
              </optgroup>
              <optgroup label="American English — Male">
                <option value="am_adam">Adam — US Male</option>
                <option value="am_michael">Michael — US Male</option>
                <option value="am_echo">Echo — US Male</option>
                <option value="am_eric">Eric — US Male</option>
                <option value="am_fenrir">Fenrir — US Male</option>
                <option value="am_liam">Liam — US Male</option>
                <option value="am_onyx">Onyx — US Male</option>
                <option value="am_puck">Puck — US Male</option>
                <option value="am_santa">Santa — US Male</option>
              </optgroup>
              <optgroup label="British English — Female">
                <option value="bf_emma">Emma — UK Female</option>
                <option value="bf_alice">Alice — UK Female</option>
                <option value="bf_isabella">Isabella — UK Female</option>
                <option value="bf_lily">Lily — UK Female</option>
              </optgroup>
              <optgroup label="British English — Male">
                <option value="bm_george">George — UK Male</option>
                <option value="bm_daniel">Daniel — UK Male</option>
                <option value="bm_fable">Fable — UK Male</option>
                <option value="bm_lewis">Lewis — UK Male</option>
              </optgroup>'''
if old_voices in html:
    html = html.replace(old_voices, new_voices)
if 'id="voice-mp3-download"' not in html:
    html = html.replace(
        '<a id="voice-download" class="download-btn" download="ai-voice.wav">WAV ڈاؤن لوڈ کریں</a>',
        '''<div class="download-options">
              <a id="voice-download" class="download-btn" download="ai-voice.wav">WAV ڈاؤن لوڈ کریں</a>
              <label class="bitrate-control" for="mp3-bitrate">MP3 کوالٹی
                <select id="mp3-bitrate" aria-label="MP3 bitrate"><option value="128" selected>128 kbps</option><option value="192">192 kbps</option></select>
              </label>
              <a id="voice-mp3-download" class="download-btn" download="ai-voice.mp3">MP3 ڈاؤن لوڈ کریں</a>
            </div>'''
    )
html = html.replace(
    "ابتدائی ورژن میں Kokoro کے ذریعے انگریزی US اور UK آوازیں۔ اردو نستعلیق TTS ابھی شامل نہیں؛ اسے درست تلفظ کی جانچ کے بعد ہی شامل کیا جائے گا۔",
    "اس ورژن میں Kokoro کے ذریعے انگریزی US اور UK کی 28 آوازیں دستیاب ہیں۔ اردو اس ماڈل کی معاون زبان نہیں؛ اردو آواز کے لیے الگ TTS ماڈل درکار ہوگا۔"
)
html = html.replace(
    "MP3 export integration to be enabled after package compatibility test",
    "MP3 export uses @breezystack/lamejs 1.2.7"
)
html_file.write_text(html)

css = css_file.read_text()
if ".download-options{" not in css:
    css = css.replace(
        ".download-btn{display:inline-block;background:#e3f1ff;color:#145b96;text-decoration:none;border-radius:9px;padding:8px 14px;font-size:13px}",
        ".download-options{display:flex;flex-wrap:wrap;align-items:center;gap:9px}.bitrate-control{display:flex;align-items:center;gap:6px;color:#64748b;font-size:12px}.bitrate-control select{border:1px solid #d9e2ec;border-radius:8px;padding:7px;background:#fff;color:#25364a}.download-btn{display:inline-block;background:#e3f1ff;color:#145b96;text-decoration:none;border-radius:9px;padding:8px 14px;font-size:13px}"
    )
css_file.write_text(css)
print("Patched AI Voice Studio: MP3 export, bitrate selector, expanded English voice list.")
