// ===== FYLL I INNAN PUBLICERING =====
// paymentLink: aktuell betallänk för Lokal 290 kr/mån med 14 dagar gratis utan kort.
// Gamla grundar-/Black Week-/990-länkar är borttagna 2026-12-23 (cookie-Paket A-svepet) och ska inte återinföras.
// company: era riktiga uppgifter — visas i sidfoten, villkoren och integritetspolicyn (krävs av Stripe).
window.KOMMUNRADAR = {
  paymentLink: 'https://buy.stripe.com/eVq3cu6bS4Ezdzn328g7e0y',  // Lokal 290 kr/mån, 14 dagar gratis utan kort (aktuell länk, samma som priskortet)
  trialDays: 14,  // samma antal provdagar som betallänken har (Stripe-uppsättningen skriver ut båda)
  checkoutApiEnabled: false,  // aktiveras först när serverfunktionen är driftsatt och verifierad
  checkoutApiUrl: '/api/create-checkout-session',
  freeLink: 'https://buy.stripe.com/8x2dR857O1sn7aZ0U0g7e05',  // gratis veckobrev (0 kr, inget kort)
  portalUrl:'https://billing.stripe.com/p/login/6oUdR80Ry8UP9j7dGMg7e00',
  company: {
    name: 'Kommunradar / Alexander Pålsson (enskild firma)',
    orgnr: '19870929-3552',
    email: 'hej@kommunradar.online',
    phone: '+46 72 012 78 76',
    address: 'Rävebergsvägen 130P, 424 67 Angered'
  }
};
