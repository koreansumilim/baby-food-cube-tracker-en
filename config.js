/* ==========================================================================
   CubeShelf — Baby Food Cube & Freezer Inventory Tracker
   Site settings · edit this file only; changes apply on the next load (no build).

   1) Site URL — siteUrl
   2) Overseas affiliate slot — affiliate
      - No affiliate link yet, so enabled: false / url: ''.
      - While off, the card shows only neutral freezer-prep tips (no link, no ad).
      - When a link is approved, put it in url and set enabled: true: the same
        tip card then adds a "Shop freezer essentials" link with a small
        sponsored disclosure line.
   3) Printable labels / menu sheet PDF slot — guide
      - When a product exists, put its URL in url and set enabled: true.
      - Until then, a non-clickable "coming soon" note is shown (showPlaceholder).
   ========================================================================== */

window.CUBESHELF_CONFIG = {
  siteName: 'CubeShelf',
  siteTagline: 'Baby Food Cube & Freezer Inventory Tracker',
  siteUrl: 'https://koreansumilim.github.io/baby-food-cube-tracker-en/',
  storageKey: 'cubeshelf.v1.state',

  /* Storage limit choices (the caregiver picks on screen) */
  shelfLife: {
    defaultMode: 'std7',
    options: [
      { mode: 'std7', label: '7-day guideline', days: 7 },
      { mode: 'home14', label: '14-day home', days: 14 }
    ]
  },

  /* Overseas affiliate slot — off until a link is approved (tips only) */
  affiliate: {
    enabled: false,
    badge: 'Prep check',
    title: 'Get your freezer labels ready',
    lead: 'Once the cubes add up, a name and a date on each one make the next batch easy to pull.',
    tips: [
      'Freeze in single-serving cubes (about 1 oz / 15–30 g) and always write the date.',
      'Clear-lid containers or freezer bags make first-in, first-out simple.',
      'Use a permanent marker or waterproof labels so they do not smear in the freezer.',
      'Once a cube is thawed, do not refreeze it — use it that day.'
    ],
    ctaLabel: 'Shop freezer essentials',
    url: '',
    disclosure: 'As an affiliate, CubeShelf may earn a small commission from qualifying purchases.'
  },

  /* Printable labels & weekly menu sheet PDF slot — coming soon */
  guide: {
    enabled: false,
    showPlaceholder: true,
    badge: 'Printable',
    title: 'Printable cube labels & weekly menu sheet (PDF)',
    description: 'Labels for freezer cubes and a one-week menu sheet to print at home.',
    placeholderNote: 'Printable labels & menu sheet coming soon',
    url: '',
    ctaLabel: 'View printable PDF',
    rel: 'noopener'
  }
};
