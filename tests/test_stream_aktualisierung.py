import shutil
import subprocess

import pytest


def test_stiller_stream_verbindet_sich_ohne_seitenreload_neu():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js für die Streamprüfung erforderlich")
    ergebnis = subprocess.run([node, "-e", r"""
const fs = require('node:fs'), vm = require('node:vm');
const assert = require('node:assert/strict');
const quelle = fs.readFileSync('static/js/main.js', 'utf8');
let jetzt = 100000, timer, datenabrufe = 0;
const verbindungen = [];
const kontext = {
    Date: {now: () => jetzt}, currentVehicle: 'testauto', eventSource: null,
    streamWiederverbindungsTimer: null, statusAbfrageTimer: null,
    streamLetzterEmpfang: null, lastStreamTimestamp: null,
    STREAM_WIEDERVERBINDUNG_MS: 250, STREAM_MAX_VERZOEGERUNG_MS: 10000,
    STREAM_MAX_STILLE_MS: 15000,
    showLoading() {}, handleData() {}, aktualisiereStreamSignal() {},
    streamIstVerzoegert: () => false,
    setTimeout(funktion) {timer = funktion; return 1;}, clearTimeout() {},
    $: {getJSON() {datenabrufe++;}},
    EventSource: function() {
        this.geschlossen = false;
        this.close = () => {this.geschlossen = true;};
        this.addEventListener = (name, funktion) => {this[name] = funktion;};
        verbindungen.push(this);
    }
};
vm.createContext(kontext);
for (const name of ['pruefeStreamVerbindung', 'verzoegertenStreamNeuStarten', 'startStream']) {
    const start = quelle.indexOf('function ' + name + '(');
    assert.notEqual(start, -1, name + ' fehlt');
    const ende = quelle.indexOf('\nfunction ', start + 1);
    vm.runInContext(quelle.slice(start, ende), kontext);
}
kontext.startStream();
jetzt += 15000;
kontext.pruefeStreamVerbindung();
assert.equal(verbindungen[0].geschlossen, true);
assert.equal(datenabrufe, 1);
kontext.pruefeStreamVerbindung();
assert.equal(datenabrufe, 1, 'Kein mehrfacher Neustart während Wiederverbindung');
timer();
assert.equal(verbindungen.length, 2);
// Heartbeats halten einen Stream auch bei unveränderten Temperaturwerten offen.
for (let i = 0; i < 5; i++) {
    jetzt += 10000;
    verbindungen[1].stream({data: JSON.stringify({stream_heartbeat_at: jetzt})});
    kontext.pruefeStreamVerbindung();
}
assert.equal(verbindungen[1].geschlossen, false);
// Auch Datennachrichten zählen als Lebenszeichen.
jetzt += 10000;
verbindungen[1].onmessage({data: JSON.stringify({climate_state: {inside_temp: 23}})});
kontext.pruefeStreamVerbindung();
assert.equal(verbindungen[1].geschlossen, false);
// Offline-Statusabfragen bleiben zuständig, kein konkurrierender Streamstart.
kontext.statusAbfrageTimer = 2;
jetzt += 20000;
kontext.pruefeStreamVerbindung();
assert.equal(verbindungen[1].geschlossen, false);
kontext.statusAbfrageTimer = null;
kontext.pruefeStreamVerbindung();
assert.equal(verbindungen[1].geschlossen, true);
"""], capture_output=True, text=True, timeout=10)
    assert ergebnis.returncode == 0, ergebnis.stdout + ergebnis.stderr


# © 2026 Erik Schauer, do1ffe@darc.de
