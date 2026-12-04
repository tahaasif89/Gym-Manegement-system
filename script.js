// ============================================================
// HEXA GYM - Gym Management System (Flask) - client-side scripts
// ============================================================

document.addEventListener('DOMContentLoaded', function () {

    // ---------- Sidebar toggle (mobile) ----------
    var sidebarToggle = document.getElementById('sidebarToggle');
    var sidebar = document.getElementById('sidebar');
    var overlay = document.getElementById('sidebarOverlay');
    if (sidebarToggle && sidebar && overlay) {
        sidebarToggle.addEventListener('click', function () {
            sidebar.classList.toggle('open');
            overlay.classList.toggle('show');
        });
        overlay.addEventListener('click', function () {
            sidebar.classList.remove('open');
            overlay.classList.remove('show');
        });
    }

    // ---------- Delete confirmation ----------
    document.querySelectorAll('.btn-delete').forEach(function (el) {
        el.addEventListener('click', function (e) {
            if (!confirm('Are you sure you want to delete this record?')) e.preventDefault();
        });
    });

    // ---------- Pay Online page ----------
    var payPlan = document.getElementById('payPlan');
    if (payPlan) {
        // Update the amount when the plan select changes
        payPlan.addEventListener('change', function () {
            var opt = this.options[this.selectedIndex];
            var price = opt.getAttribute('data-price');
            if (price) {
                document.getElementById('payAmount').value = price;
                updatePayBtn();
            }
        });
        updatePayBtn();
    }

    // Payment method selection
    document.querySelectorAll('.pay-method').forEach(function (card) {
        card.addEventListener('click', function () {
            document.querySelectorAll('.pay-method').forEach(function (m) { m.classList.remove('selected'); });
            this.classList.add('selected');
            var method = this.getAttribute('data-method');
            document.getElementById('selectedMethod').value = method;

            var isCard = (method === 'Visa Card' || method === 'Mastercard' || method === 'Stripe');
            var isWallet = (method === 'PayPal' || method === 'Google Pay' || method === 'Apple Pay');
            document.getElementById('cardForm').style.display = isCard ? 'block' : 'none';
            document.getElementById('walletForm').style.display = isWallet ? 'block' : 'none';
            document.getElementById('cashForm').style.display = (method === 'Cash') ? 'block' : 'none';

            document.getElementById('payBtnText').textContent = (method === 'Cash') ? 'Record Cash Payment' : 'Pay Now with ' + method;
        });
    });

    // Card number formatting + type detection (Visa starts with 4, Mastercard with 5)
    var cardNumber = document.getElementById('cardNumber');
    if (cardNumber) {
        cardNumber.addEventListener('input', function () {
            var v = this.value.replace(/\D/g, '').slice(0, 16);
            this.value = v.replace(/(\d{4})(?=\d)/g, '$1 ');
            var t = document.getElementById('cardType');
            if (v.startsWith('4')) t.textContent = '💳 Visa Card detected';
            else if (v.startsWith('5')) t.textContent = '💳 Mastercard detected';
            else t.textContent = '';
        });
    }

    // Pay button: show processing spinner, then submit the form
    var payForm = document.getElementById('payForm');
    if (payForm) {
        payForm.addEventListener('submit', function (e) {
            var amount = parseInt(document.getElementById('payAmount').value || 0);
            if (amount <= 0) { e.preventDefault(); alert('Please enter a valid amount'); return; }
            var method = document.getElementById('selectedMethod').value;
            var btn = document.getElementById('payBtn');
            btn.innerHTML = '<span class="spinner"></span> Processing... Paying via ' + method;
            btn.disabled = true;
            // Let the form submit after a short demo processing delay
            setTimeout(function () { payForm.submit(); }, 1200);
            e.preventDefault();
        });
    }

    function updatePayBtn() {
        var el = document.getElementById('payBtnAmount');
        if (!el) return;
        var amount = parseInt(document.getElementById('payAmount').value || 0);
        el.textContent = 'Rs. ' + amount.toLocaleString();
    }

    // ---------- Admin: Add Payment auto-fill ----------
    var subscriptionSelect = document.getElementById('subscriptionSelect');
    if (subscriptionSelect) {
        subscriptionSelect.addEventListener('change', function () {
            var opt = this.options[this.selectedIndex];
            var memberId = opt.getAttribute('data-member');
            var price = opt.getAttribute('data-price');
            if (memberId) document.getElementById('memberSelect').value = memberId;
            if (price) document.getElementById('amountInput').value = price;
        });
    }
});
