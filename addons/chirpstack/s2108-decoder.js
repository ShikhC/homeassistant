// ChirpStack v4 JavaScript payload decoder for Seeed SenseCAP S2108
// (Soil Temperature, Moisture, EC, Pore EC, Permittivity, Battery).
// Paste into Device Profile -> Codec -> JavaScript functions on the
// SenseCAP M2 Gateway's built-in Local Network Server (ChirpStack).
function decodeUplink(input) {
  const b = input.bytes;
  const data = {};
  const map = {
    0x1006: "soil_temp_c",
    0x1007: "soil_moisture_pct",
    0x100c: "soil_ec_ds_m",
    0x106c: "pore_ec_ds_m",
    0x106d: "permittivity",
  };
  let i = 0;
  while (i + 7 <= b.length - 2) {
    const type = b[i];
    if (type === 0x01) {
      const id = b[i + 1] | (b[i + 2] << 8);
      const raw = b[i + 3] | (b[i + 4] << 8) | (b[i + 5] << 16) | (b[i + 6] << 24);
      if (map[id]) data[map[id]] = Math.round(raw) / 1000.0;
      i += 7;
    } else if (type === 0x07 && i + 5 <= b.length - 2) {
      data.battery_pct = b[i + 1] | (b[i + 2] << 8);
      i += 5;
    } else {
      break;
    }
  }
  return { data };
}
