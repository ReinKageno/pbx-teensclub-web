const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function setup() {
    const events = {};
    const element = () => ({
        hidden: false, disabled: false, value: '', textContent: '',
        addEventListener(name, fn) {
            this[name] = fn;
        },
        focus() {
        },
    });
    const reporter = element();
    const amount = element();
    const description = element();
    const io = element();
    const status = element();
    const note = element();
    const error = element();
    const save = element();
    const payment = {
        value: '', options: ['', 'bank_transfer', 'e_wallet', 'qris', 'cash'].map(value => ({value})),
        querySelectorAll() {
            return this.options.filter(option => option.dataset?.existingMethod);
        },
        add(option) {
            option.remove = () => {
                this.options = this.options.filter(item => item !== option);
            };
            this.options.push(option);
        },
    };
    const form = Object.assign(element(), {
        elements: {reporter, amount, description, payment_method: payment, io, status},
        querySelector(selector) {
            return {'.edit-error': error, '.reporter-account-note': note, '[type="submit"]': save}[selector];
        },
    });
    const details = element();
    const actions = element();
    const edit = element();
    const cancel = element();
    const dialog = Object.assign(element(), {
        dataset: {},
        querySelector(selector) {
            return {
                '.detail-grid': details, '#donation-view-actions': actions, '#donation-edit-form': form,
                '#edit-donation-button': edit, '#cancel-donation-edit': cancel
            }[selector];
        },
    });
    let request;
    let reloaded = false;
    const context = {
        document: {
            querySelector: () => dialog, addEventListener(name, fn) {
                events[name] = fn;
            }
        },
        Option: function (text, value) {
            this.text = text;
            this.value = value;
            this.dataset = {};
        },
        fetch: async (url, options) => {
            request = {url, options};
            return {ok: true};
        },
        window: {
            location: {
                reload() {
                    reloaded = true;
                }
            }
        },
    };
    vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../resources/static/js/donation-edit.js'), 'utf8'), context);
    const select = dataset => events.click({target: {closest: () => ({dataset})}});
    return {
        select, reporter, amount, description, payment, io, status, note, form, edit, details,
        request: () => request, reloaded: () => reloaded
    };
}

test('loads donation fields and saves using the edit endpoint', async () => {
    const ui = setup();
    ui.select({
        id: '42', reporter: 'Ada', reporterEditable: 'true', amountRaw: '12000',
        description: 'Books', paymentRaw: 'qris', type: 'Income', status: 'Confirmed'
    });
    ui.edit.click();
    assert.equal(ui.details.hidden, true);
    assert.equal(ui.reporter.value, 'Ada');
    assert.equal(ui.reporter.placeholder, 'Ada');
    assert.equal(ui.amount.value, '12000');
    assert.equal(ui.amount.placeholder, '12000');
    assert.equal(ui.description.value, 'Books');
    assert.equal(ui.description.placeholder, 'Enter a message');
    assert.equal(ui.payment.value, 'qris');
    assert.equal(ui.io.value, 'income');
    assert.equal(ui.status.value, 'confirmed');
    await ui.form.submit({
        preventDefault() {
        }
    });
    const request = ui.request();
    assert.equal(request.url, '/donation/edit?donation_id=42');
    assert.equal(request.options.method, 'PATCH');
    assert.equal(JSON.parse(request.options.body).reporter, 'Ada');
    assert.equal(JSON.parse(request.options.body).payment_method, 'qris');
    assert.equal(ui.reloaded(), true);
});

test('preserves existing payment methods and linked reporters when switching rows', async () => {
    const ui = setup();
    ui.select({
        id: '1', reporter: 'Member', reporterEditable: 'false', amountRaw: '10',
        paymentRaw: 'gopay', type: 'Income', status: 'Pending'
    });
    assert.equal(ui.reporter.disabled, true);
    assert.equal(ui.note.hidden, false);
    assert.equal(ui.payment.value, 'gopay');
    await ui.form.submit({
        preventDefault() {
        }
    });
    assert.equal('reporter' in JSON.parse(ui.request().options.body), false);
    ui.select({
        id: '2', reporter: 'Guest', reporterEditable: 'true', amountRaw: '20',
        paymentRaw: '', type: 'Expense', status: 'Pending'
    });
    assert.equal(ui.reporter.disabled, false);
    assert.equal(ui.note.hidden, true);
    assert.equal(ui.reporter.placeholder, 'Guest');
    assert.equal(ui.amount.placeholder, '20');
    assert.equal(ui.description.value, '');
    assert.equal(ui.description.placeholder, 'Enter a message');
    assert.equal(ui.payment.value, '');
    assert.equal(ui.payment.options.some(option => option.value === 'gopay'), false);
});
