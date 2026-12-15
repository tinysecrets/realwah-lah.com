import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Home, Gift, CalendarDays, Gamepad2, HelpCircle, Coins,
  Wallet, Zap, ArrowUpFromLine, ChevronLeft, ChevronRight,
} from 'lucide-react';

/* Shared shell pattern: labeled left sidebar on desktop, labeled bottom
   nav on mobile, plus a big promo carousel. Original WAH-LAH art/copy;
   only offers the site already runs are promoted here. */

const NAV = [
  { label: 'Home', icon: Home, welcome: '/welcome', tab: 'games' },
  { label: 'Promotions', icon: Gift, welcome: '/welcome#promotions', href: '/welcome#promotions' },
  { label: 'Events', icon: CalendarDays, welcome: '/welcome#stats', href: '/welcome#stats' },
  { label: 'Live Games', icon: Gamepad2, welcome: '/welcome#games', tab: 'games' },
  { label: 'How It Works', icon: HelpCircle, welcome: '/welcome#how', href: '/welcome#how' },
  { label: "Don't Have Crypto?", icon: Coins, welcome: '/welcome#payments', href: '/welcome#payments' },
  { label: 'Deposit', icon: Wallet, welcome: '/register', tab: 'deposit' },
  { label: 'Lightning Deposit', icon: Zap, welcome: '/login', tab: 'deposit' },
  { label: 'Withdrawal', icon: ArrowUpFromLine, welcome: '/login', tab: 'withdraw' },
];

const SHELL_CSS = `
.wl-shell-nav{position:fixed;left:0;top:0;bottom:0;width:232px;z-index:1200;display:flex;flex-direction:column;background:linear-gradient(180deg,#2a0a5e 0%,#1d0642 70%,#170333 100%);border-right:1px solid rgba(255,196,0,.35);color:#fff;font-family:inherit}
.wl-shell-logo{display:flex;align-items:center;gap:10px;padding:20px 18px 14px;text-decoration:none;color:#fff}
.wl-shell-logo img{width:40px;height:40px;object-fit:contain}
.wl-shell-logo b{font-size:21px;letter-spacing:.04em;line-height:1}
.wl-shell-logo small{display:block;font-size:10px;letter-spacing:.22em;color:#ffc400;margin-top:4px;font-weight:700}
.wl-shell-links{display:flex;flex-direction:column;gap:2px;padding:8px 10px;overflow-y:auto;flex:1}
.wl-shell-link{display:flex;align-items:center;gap:12px;padding:11px 12px;border-radius:10px;color:#e9e2ff;text-decoration:none;font-size:14.5px;font-weight:600;border:1px solid transparent;background:none;width:100%;text-align:left;cursor:pointer;font-family:inherit}
.wl-shell-link:hover{background:rgba(255,255,255,.08);color:#fff}
.wl-shell-link.is-active{background:linear-gradient(90deg,rgba(255,196,0,.22),rgba(255,196,0,.06));border-color:rgba(255,196,0,.45);color:#ffe9a8}
.wl-shell-link svg{flex:none;color:#ffc400}
.wl-shell-foot{padding:14px 16px 18px;border-top:1px solid rgba(255,255,255,.12);display:flex;flex-direction:column;gap:10px}
.wl-shell-coins{display:flex;gap:8px;align-items:center}
.wl-shell-coin{display:inline-flex;align-items:center;gap:5px;font-size:11px;font-weight:800;letter-spacing:.06em;padding:5px 9px;border-radius:999px;background:rgba(255,255,255,.09);border:1px solid rgba(255,255,255,.18);color:#fff}
.wl-shell-age{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border-radius:50%;border:2px solid #ff5252;color:#fff;font-size:11px;font-weight:900;background:rgba(255,82,82,.15)}
.wl-shell-note{font-size:11px;color:#cbbcf5;line-height:1.45}
@media(min-width:1024px){body.wl-has-shell #root{margin-left:232px}}
@media(max-width:1023px){
  body.wl-has-shell #root{padding-bottom:78px}
  .wl-shell-nav{top:auto;right:0;width:auto;height:70px;flex-direction:row;border-right:none;border-top:1px solid rgba(255,196,0,.4)}
  .wl-shell-logo,.wl-shell-foot{display:none}
  .wl-shell-links{flex-direction:row;overflow-x:auto;overflow-y:hidden;padding:6px 8px;gap:4px;scrollbar-width:none}
  .wl-shell-link{flex-direction:column;gap:3px;padding:7px 10px;font-size:10.5px;white-space:nowrap;width:auto;align-items:center;text-align:center}
}
.wl-promo{max-width:1240px;margin:0 auto;padding:104px 20px 8px}
.wl-promo-card{position:relative;overflow:hidden;border-radius:22px;background:linear-gradient(105deg,#3b0f7a 0%,#5b21b6 52%,#7c3aed 100%);border:1px solid rgba(255,196,0,.5);box-shadow:0 24px 60px rgba(43,10,94,.35);display:grid;grid-template-columns:1.25fr .75fr;min-height:300px}
.wl-promo-copy{padding:42px 44px;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;gap:14px;color:#fff}
.wl-promo-eyebrow{display:inline-flex;width:fit-content;max-width:100%;padding:6px 14px;border-radius:999px;background:rgba(255,196,0,.16);border:1px solid rgba(255,196,0,.65);color:#ffe9a8;font-size:12px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}
.wl-promo-amount{font-size:clamp(44px,6vw,76px);line-height:.95;font-weight:900;letter-spacing:-.01em;color:#fff}
.wl-promo-amount em{font-style:normal;color:#ffc400}
.wl-promo-sub{font-size:17px;line-height:1.5;color:#ede9fe;max-width:520px;margin:0}
.wl-promo-cta{display:inline-flex;align-items:center;gap:8px;background:linear-gradient(180deg,#ffd84d,#ffb300);color:#2a1500;font-weight:900;letter-spacing:.06em;font-size:16px;padding:15px 34px;border-radius:999px;text-decoration:none;border:none;cursor:pointer;box-shadow:0 10px 26px rgba(255,179,0,.4)}
.wl-promo-cta:hover{filter:brightness(1.06)}
.wl-promo-terms{font-size:12px;color:#d6c9f7;line-height:1.5;max-width:540px}
.wl-promo-art{position:relative;display:flex;align-items:flex-end;justify-content:center;background:linear-gradient(180deg,rgba(255,196,0,.14),rgba(255,196,0,0) 65%)}
.wl-promo-art img{max-height:320px;width:auto;max-width:100%;object-fit:contain;filter:drop-shadow(0 18px 28px rgba(0,0,0,.35))}
.wl-promo-nav{position:absolute;right:18px;bottom:16px;display:flex;gap:8px;align-items:center;z-index:2}
.wl-promo-arrow{width:38px;height:38px;border-radius:50%;border:1px solid rgba(255,255,255,.45);background:rgba(29,6,66,.55);color:#fff;display:inline-flex;align-items:center;justify-content:center;cursor:pointer}
.wl-promo-dot{width:9px;height:9px;border-radius:50%;border:none;background:rgba(255,255,255,.4);cursor:pointer;padding:0}
.wl-promo-dot.is-on{background:#ffc400}
@media(max-width:760px){.wl-promo{padding:88px 14px 4px}.wl-promo-card{grid-template-columns:1fr;min-height:0}.wl-promo-copy{padding:30px 24px 8px}.wl-promo-art img{max-height:210px}}
`;

export function ShellNav({ mode = 'welcome', activeTab, onSelect }) {
  useEffect(() => {
    document.body.classList.add('wl-has-shell');
    return () => document.body.classList.remove('wl-has-shell');
  }, []);
  return (
    <aside className="wl-shell-nav" aria-label="Site">
      <style>{SHELL_CSS}</style>
      <Link className="wl-shell-logo" to={mode === 'members' ? '/' : '/welcome'}>
        <img src="/mascots/genie_face.png" alt="" onError={(e) => { e.currentTarget.style.display = 'none'; }} />
        <span><b>WAH-LAH</b><small>WHERE THE WIN APPEARS</small></span>
      </Link>
      <nav className="wl-shell-links">
        {NAV.map((item) => {
          const Icon = item.icon;
          const isActive = mode === 'members' && item.tab && item.tab === activeTab;
          if (mode === 'members' && item.tab && onSelect) {
            return (
              <button key={item.label} type="button" data-testid={`shell-nav-${item.label.toLowerCase().replace(/[^a-z]+/g, '-')}`}
                className={`wl-shell-link${isActive ? ' is-active' : ''}`} onClick={() => onSelect(item.tab)}>
                <Icon size={19} /><span>{item.label}</span>
              </button>
            );
          }
          const to = mode === 'members' ? (item.href || '/') : item.welcome;
          const isAnchor = to.includes('#');
          return isAnchor ? (
            <a key={item.label} className="wl-shell-link" href={to}><Icon size={19} /><span>{item.label}</span></a>
          ) : (
            <Link key={item.label} className="wl-shell-link" to={to}><Icon size={19} /><span>{item.label}</span></Link>
          );
        })}
      </nav>
      <div className="wl-shell-foot">
        <div className="wl-shell-coins">
          <span className="wl-shell-age" aria-label="21 and over only">21+</span>
          <span className="wl-shell-coin">₿ BTC</span>
          <span className="wl-shell-coin">Ł LTC</span>
          <span className="wl-shell-coin">Ð DOGE</span>
        </div>
        <div className="wl-shell-note">Play responsibly. 21+ only where sweepstakes play is permitted.</div>
      </div>
    </aside>
  );
}

const SLIDES = [
  {
    eyebrow: '$10 Free Play Bonus \u00b7 Verified Players',
    amount: <>$10 <em>FREE PLAY</em></>,
    sub: 'Verify your account, make your first $10 deposit, and the Genie adds $10 in Free Play on top.',
    cta: 'CLAIM NOW', to: '/register',
    terms: 'Verified players 21+. $10 deposit required for this bonus. See Official Rules and FAQ for the free alternate method of entry (AMOE) \u2014 no purchase necessary to enter the sweepstakes.',
  },
  {
    eyebrow: 'First Deposit Match',
    amount: <>100% <em>MATCH</em></>,
    sub: 'Your first deposit is matched 100% in Free Play, up to $500. Deposit $50, play with $100.',
    cta: 'CLAIM NOW', to: '/register',
    terms: 'First deposit only, up to $500 in Free Play. Verified players 21+. Terms in the Official Rules.',
  },
];

export function PromoCarousel({ compact = false }) {
  const [index, setIndex] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setIndex((i) => (i + 1) % SLIDES.length), 7000);
    return () => clearInterval(t);
  }, []);
  const slide = SLIDES[index];
  return (
    <section className="wl-promo" id="promotions" aria-label="Promotions" style={compact ? { paddingTop: 18 } : undefined}>
      <style>{SHELL_CSS}</style>
      <div className="wl-promo-card">
        <div className="wl-promo-copy">
          <span className="wl-promo-eyebrow">{slide.eyebrow}</span>
          <div className="wl-promo-amount">{slide.amount}</div>
          <p className="wl-promo-sub">{slide.sub}</p>
          <Link className="wl-promo-cta" to={slide.to} data-testid="promo-claim-now">{slide.cta}</Link>
          <div className="wl-promo-terms">{slide.terms}</div>
        </div>
        <div className="wl-promo-art" aria-hidden="true">
          <img src="/mascots/genie_hero.png" alt="" onError={(e) => { e.currentTarget.style.display = 'none'; }} />
        </div>
        <div className="wl-promo-nav">
          <button type="button" className="wl-promo-arrow" aria-label="Previous promotion" onClick={() => setIndex((index - 1 + SLIDES.length) % SLIDES.length)}><ChevronLeft size={18} /></button>
          {SLIDES.map((s, i) => (
            <button key={s.eyebrow} type="button" aria-label={`Promotion ${i + 1}`} className={`wl-promo-dot${i === index ? ' is-on' : ''}`} onClick={() => setIndex(i)} />
          ))}
          <button type="button" className="wl-promo-arrow" aria-label="Next promotion" onClick={() => setIndex((index + 1) % SLIDES.length)}><ChevronRight size={18} /></button>
        </div>
      </div>
    </section>
  );
}
