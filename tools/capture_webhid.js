// Keychron WebHID-opsamler
// Indsæt i Chrome/Edge DevTools-konsollen (F12 -> Console) på launcher.keychron.com,
// mens musen er forbundet i Launcher. Logger alt, Launcher sender til og modtager fra musen.
// Når du er færdig: skriv  khidSave()  i konsollen for at hente en .json-fil.
(() => {
  const hex = (d) => {
    if (!d) return "";
    const u8 = d instanceof DataView
      ? new Uint8Array(d.buffer, d.byteOffset, d.byteLength)
      : ArrayBuffer.isView(d) ? new Uint8Array(d.buffer, d.byteOffset, d.byteLength)
      : new Uint8Array(d);
    return [...u8].map((b) => b.toString(16).padStart(2, "0")).join(" ");
  };
  const log = (window.__khid = window.__khid || { events: [], devices: {}, marks: [] });
  const t0 = performance.now();
  const ts = () => Math.round(performance.now() - t0);
  const devInfo = (dev) => {
    const key = `${dev.vendorId.toString(16)}:${dev.productId.toString(16)}`;
    if (!log.devices[key]) {
      log.devices[key] = {
        productName: dev.productName,
        vendorId: "0x" + dev.vendorId.toString(16),
        productId: "0x" + dev.productId.toString(16),
        collections: dev.collections.map((c) => ({
          usagePage: "0x" + c.usagePage.toString(16),
          usage: "0x" + c.usage.toString(16),
          outputReports: c.outputReports.map((r) => r.reportId),
          inputReports: c.inputReports.map((r) => r.reportId),
          featureReports: c.featureReports.map((r) => r.reportId),
        })),
      };
    }
    return key;
  };
  const P = HIDDevice.prototype;
  if (!P.__khidPatched) {
    for (const fn of ["sendReport", "sendFeatureReport", "receiveFeatureReport"]) {
      const orig = P[fn];
      P[fn] = async function (...args) {
        const dev = devInfo(this);
        const e = { t: ts(), dir: fn === "receiveFeatureReport" ? "GETFEAT" : fn === "sendFeatureReport" ? "SETFEAT" : "OUT",
                    dev, reportId: args[0], data: hex(args[1]) };
        const r = await orig.apply(this, args);
        if (fn === "receiveFeatureReport") e.resp = hex(r);
        log.events.push(e);
        console.log("[khid]", e.dir, "id", e.reportId, e.data || "", e.resp ? "-> " + e.resp : "");
        return r;
      };
    }
    P.__khidPatched = true;
  }
  const attach = (dev) => {
    if (dev.__khidListen) return;
    dev.__khidListen = true;
    const key = devInfo(dev);
    dev.addEventListener("inputreport", (ev) => {
      const e = { t: ts(), dir: "IN", dev: key, reportId: ev.reportId, data: hex(ev.data) };
      log.events.push(e);
      console.log("[khid] IN id", e.reportId, e.data);
    });
  };
  const origOpen = P.open;
  if (!P.__khidOpen) {
    P.open = async function (...a) { const r = await origOpen.apply(this, a); attach(this); return r; };
    P.__khidOpen = true;
  }
  navigator.hid.getDevices().then((ds) => ds.forEach((d) => { devInfo(d); if (d.opened) attach(d); }));

  // Sæt et mærke i loggen, før du gør noget: khidMark("skifter til profil 2")
  window.khidMark = (txt) => { log.marks.push({ t: ts(), txt }); log.events.push({ t: ts(), dir: "MARK", txt }); console.log("[khid] ----", txt); };
  window.khidSave = () => {
    const blob = new Blob([JSON.stringify(log, null, 1)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "keychron_capture.json";
    a.click();
  };
  console.log("[khid] Opsamling kører. Brug khidMark('tekst') før hver handling og khidSave() til sidst.");
})();
