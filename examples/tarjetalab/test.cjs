// Ejecuta con Node.js 20+ en la carpeta de la demo. Sin paquetes ni servicios externos.
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const test = require('node:test');

const html = readFileSync(join(__dirname, 'index.html'), 'utf8');
const core = html.match(/<script id="lab-core">([\s\S]*?)<\/script>/)[1];
// Se prueba el código exacto que utiliza la interfaz, sin una segunda implementación.
const api = vm.runInNewContext(core + '\n({makeBatch, groups, serialize, cases, brands})', {});
const fixtures = [
  ['visa', 0, '4242424242424242', 'Pago aprobado'],
  ['mc', 0, '5555555555554444', 'Pago aprobado'],
  ['amex', 0, '378282246310005', 'Pago aprobado'],
  ['discover', 0, '6011111111111117', 'Pago aprobado'],
  ['visa', 1, '4000000000003220', 'Autenticación 3D Secure'],
  ['visa', 2, '4000000000009995', 'Fondos insuficientes'],
  ['visa', 3, '4000000000000002', 'Pago rechazado'],
  ['visa', 4, '4000000000000069', 'Tarjeta caducada'],
  ['visa', 5, '4000000000000127', 'CVC incorrecto'],
  ['visa', 6, '4000000000000119', 'Error de procesamiento']
];

for (const [brand, scenario, number, title] of fixtures) {
  test(brand + ' / ' + title + ' / 50 registros', () => {
    const rows = api.makeBatch(brand, scenario, 50);
    assert.equal(rows.length, 50);
    assert.equal(new Set(rows.map(r => r.id)).size, 50);
    const json = JSON.parse(api.serialize(rows, 'json'));
    const csv = api.serialize(rows, 'csv').split('\r\n');
    assert.equal(json.length, 50);
    assert.equal(csv.length, 51);
    assert.equal(csv[0].trim(), 'modo;marca;numero;titular;caducidad;cvc;escenario');
    rows.forEach((r, i) => {
      assert.equal(r.number, number);
      assert.equal(api.groups(r).join(''), number);
      assert.match(r.cvc, brand === 'amex' ? /^\d{4}$/ : /^\d{3}$/);
      assert.match(r.expiry, /^(0[1-9]|1[0-2])\/\d\d$/);
      const delta = (100 + Number(r.expiry.slice(-2)) - new Date().getFullYear() % 100) % 100;
      assert.ok(delta >= 1 && delta <= 5);
      assert.ok(r.holder.trim());
      assert.equal(json[i].modo, 'prueba');
      assert.equal(json[i].escenario, title);
      assert.equal(json[i].numero, number);
      assert.equal(json[i].cvc, r.cvc);
      assert.equal(json[i].caducidad, r.expiry);
      assert.equal(csv[i + 1], Object.values(json[i]).map(x => '"' + x + '"').join(';'));
    });
  });
}
test('Solo se aceptan marcas y escenarios del catálogo', () => {
  assert.equal(Object.keys(api.brands).length, 4);
  assert.equal(api.cases.length, 7);
  for (const [brand, scenario] of [['otra',0],['visa',7],['mc',1],['amex',2],['discover',4]]) {
    assert.throws(() => api.makeBatch(brand, scenario, 1), /no admitida/);
  }
});
test('Límites de lote y exportación', () => {
  for (const n of [-1, 0, 1.5, 51, NaN]) assert.throws(() => api.makeBatch('visa', 0, n), /Cantidad/);
  assert.equal(api.makeBatch('visa', 0, 1).length, 1);
  assert.throws(() => api.serialize([], 'csv'), /formato/);
  const item = {...api.makeBatch('amex', 0, 1)[0], cvc:'0012'};
  assert.equal(JSON.parse(api.serialize([item], 'json'))[0].cvc, '0012');
  assert.match(api.serialize([item], 'csv'), /;"0012";/);
});
