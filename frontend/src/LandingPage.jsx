import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, Zap, Shield, Gift, Gamepad2, CreditCard, Bitcoin,
  Clock, ChevronDown, Sparkles, Users, Lock, Trophy, BadgeCheck
} from 'lucide-react';
import GAME_COVER_ART, { logoForName } from './components/GameCoverArt';
import './LandingPage.css';
import MakeoverSections from './components/MakeoverSections';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL || 'https://api.wah-lah.com';
const API = `${BACKEND_URL}/api`;

/* ---------------------------------------------------------------------------
 * timeAgo — "2h ago" style relative timestamps for the payout feed.
 * ------------------------------------------------------------------------ */
const timeAgo = (iso) => {
  if (!iso) return '';
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return '';
  const secs = Math.max(0, Math.floor((Date.now() - then) / 1000));
  if (secs < 60) return 'just now';
  const mins = Math.floor(secs / 60);
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days}d ago`;
  const weeks = Math.floor(days / 7);
  if (weeks < 5) return `${weeks}w ago`;
  const months = Math.floor(days / 30);
  if (months < 12) return `${months}mo ago`;
  return `${Math.floor(months / 12)}y ago`;
};

/* ---------------------------------------------------------------------------
 * Custom branded SVG icons — each game gets real art, no more generic Lucide
 * stickers on colored squares. Each icon uses the game's thematic palette.
 * ------------------------------------------------------------------------ */
const GameIcons = {
  FireKirin: () => (
    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden>
      <defs>
        <radialGradient id="fk-fire" cx="50%" cy="60%" r="60%">
          <stop offset="0%" stopColor="#FFE45C" />
          <stop offset="45%" stopColor="#D43B86" />
          <stop offset="100%" stopColor="#8B0000" />
        </radialGradient>
      </defs>
      {/* flame */}
      <path d="M32 4c3 8 10 12 10 22a12 12 0 1 1-24 0c0-6 4-8 5-12 2 4 4 5 4 10 0-6 2-12 5-20z" fill="url(#fk-fire)" />
      {/* koi tail waves */}
      <path d="M14 48c6-2 10 2 18 2s12-4 18-2c-4 5-10 8-18 8s-14-3-18-8z" fill="#FFB84D" opacity="0.9" />
      <path d="M18 54c4-1 8 2 14 2s10-3 14-2c-3 3-8 5-14 5s-11-2-14-5z" fill="#D43B86" />
      <circle cx="40" cy="22" r="1.5" fill="#0A0505" />
    </svg>
  ),
  Juwa: () => (
    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden>
      <defs>
        <linearGradient id="jw-cherry" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FF5477" />
          <stop offset="100%" stopColor="#A30B2F" />
        </linearGradient>
      </defs>
      {/* stem */}
      <path d="M32 8c-2 8 6 12 2 20M32 8c2 8-6 12-2 20" stroke="#4CAF50" strokeWidth="2.5" strokeLinecap="round" fill="none" />
      {/* leaf */}
      <path d="M34 10c4-2 8 0 9 4-4 1-7-1-9-4z" fill="#6BBF59" />
      {/* cherries */}
      <circle cx="22" cy="42" r="12" fill="url(#jw-cherry)" />
      <circle cx="42" cy="44" r="12" fill="url(#jw-cherry)" />
      <ellipse cx="18" cy="38" rx="3" ry="2" fill="#FFB3C1" opacity="0.8" />
      <ellipse cx="38" cy="40" rx="3" ry="2" fill="#FFB3C1" opacity="0.8" />
    </svg>
  ),
  OrionStars: () => (
    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden>
      <defs>
        <radialGradient id="os-glow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#B8E1FF" />
          <stop offset="100%" stopColor="#0066CC" />
        </radialGradient>
      </defs>
      {/* Orion belt 3 stars */}
      <circle cx="20" cy="24" r="3" fill="url(#os-glow)" />
      <circle cx="32" cy="30" r="4" fill="url(#os-glow)" />
      <circle cx="44" cy="36" r="3" fill="url(#os-glow)" />
      {/* connecting lines */}
      <path d="M20 24L32 30L44 36" stroke="#5AB8FF" strokeWidth="1" strokeDasharray="2 2" opacity="0.6" />
      {/* shoulders */}
      <circle cx="14" cy="12" r="2" fill="#B8E1FF" />
      <circle cx="50" cy="12" r="2.5" fill="#B8E1FF" />
      {/* feet */}
      <circle cx="16" cy="52" r="2" fill="#B8E1FF" />
      <circle cx="48" cy="52" r="2" fill="#B8E1FF" />
      <path d="M14 12L20 24M50 12L44 36M20 24L16 52M44 36L48 52" stroke="#5AB8FF" strokeWidth="0.8" opacity="0.5" />
      {/* sparkle */}
      <path d="M32 30l1 3-1 3-1-3z M32 30l3 1 3-1-3-1z" fill="#FFF" opacity="0.8" />
    </svg>
  ),
  UltraPanda: () => (
    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden>
      {/* bamboo behind */}
      <rect x="8" y="14" width="4" height="36" rx="1.5" fill="#4CAF50" />
      <line x1="8" y1="24" x2="12" y2="24" stroke="#2E7D32" strokeWidth="1" />
      <line x1="8" y1="36" x2="12" y2="36" stroke="#2E7D32" strokeWidth="1" />
      {/* panda head */}
      <circle cx="36" cy="34" r="18" fill="#FAFAFA" />
      {/* ears */}
      <circle cx="22" cy="22" r="6" fill="#111" />
      <circle cx="50" cy="22" r="6" fill="#111" />
      {/* eyes */}
      <ellipse cx="29" cy="32" rx="4" ry="5" fill="#111" />
      <ellipse cx="43" cy="32" rx="4" ry="5" fill="#111" />
      <circle cx="29" cy="31" r="1.5" fill="#FAFAFA" />
      <circle cx="43" cy="31" r="1.5" fill="#FAFAFA" />
      {/* nose */}
      <ellipse cx="36" cy="40" rx="2.5" ry="1.8" fill="#111" />
      <path d="M36 42v2" stroke="#111" strokeWidth="1.2" />
    </svg>
  ),
  PandaMaster: () => (
    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden>
      <defs>
        <linearGradient id="pm-jade" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#A7E8BD" />
          <stop offset="100%" stopColor="#1B7F4D" />
        </linearGradient>
      </defs>
      {/* jade ring */}
      <circle cx="32" cy="32" r="22" stroke="url(#pm-jade)" strokeWidth="5" fill="none" />
      <circle cx="32" cy="32" r="22" stroke="#FFD700" strokeWidth="0.8" fill="none" opacity="0.6" />
      {/* mini panda face in center */}
      <circle cx="32" cy="32" r="10" fill="#FAFAFA" />
      <circle cx="24" cy="26" r="3" fill="#111" />
      <circle cx="40" cy="26" r="3" fill="#111" />
      <ellipse cx="28" cy="32" rx="2" ry="2.5" fill="#111" />
      <ellipse cx="36" cy="32" rx="2" ry="2.5" fill="#111" />
      <ellipse cx="32" cy="37" rx="1.5" ry="1" fill="#111" />
    </svg>
  ),
  GameVault: () => (
    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden>
      <defs>
        <linearGradient id="gv-gold" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FFE26A" />
          <stop offset="100%" stopColor="#B8860B" />
        </linearGradient>
      </defs>
      {/* vault door circle */}
      <circle cx="32" cy="32" r="24" fill="url(#gv-gold)" />
      <circle cx="32" cy="32" r="24" stroke="#8B6508" strokeWidth="1.5" fill="none" />
      <circle cx="32" cy="32" r="18" stroke="#8B6508" strokeWidth="1" fill="none" />
      {/* spokes of the dial */}
      {[0, 45, 90, 135, 180, 225, 270, 315].map(a => (
        <line key={a}
          x1={32 + Math.cos(a * Math.PI / 180) * 12}
          y1={32 + Math.sin(a * Math.PI / 180) * 12}
          x2={32 + Math.cos(a * Math.PI / 180) * 20}
          y2={32 + Math.sin(a * Math.PI / 180) * 20}
          stroke="#8B6508" strokeWidth="1.5" strokeLinecap="round" />
      ))}
      {/* center dial */}
      <circle cx="32" cy="32" r="4" fill="#8B6508" />
      <circle cx="32" cy="32" r="1.5" fill="#FFE26A" />
    </svg>
  ),
  vBlink: () => (
    <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden>
      <defs>
        <linearGradient id="vb-gem" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#E8B6FF" />
          <stop offset="50%" stopColor="#8A2BE2" />
          <stop offset="100%" stopColor="#3A0080" />
        </linearGradient>
      </defs>
      {/* diamond gem */}
      <path d="M32 8l16 14-16 34L16 22z" fill="url(#vb-gem)" />
      <path d="M32 8l16 14H16z" fill="#B87DFF" opacity="0.7" />
      <path d="M32 8L24 22l8 34M32 8l8 14-8 34M16 22h32" stroke="#FFF" strokeWidth="0.8" opacity="0.6" />
      {/* sparkles */}
      <path d="M52 14l1 3 3 1-3 1-1 3-1-3-3-1 3-1z" fill="#FFD700" />
      <path d="M12 40l.6 2 2 .6-2 .6-.6 2-.6-2-2-.6 2-.6z" fill="#FFD700" />
    </svg>
  ),
};

const GAME_PLATFORMS = [
  { id: 1, name: 'Fire Kirin',   desc: 'Underwater fishing arena',     accent: '#D43B86', Icon: GameIcons.FireKirin, Cover: GAME_COVER_ART.FireKirin, Logo: '/game-logos/fire-kirin.png' },
  { id: 2, name: 'Juwa',         desc: 'Slot-room cherry classics',    accent: '#FF2D6E', Icon: GameIcons.Juwa, Cover: GAME_COVER_ART.Juwa, Logo: '/game-logos/juwa.png' },
  { id: 3, name: 'Orion Stars',  desc: 'Galactic constellation reels', accent: '#5AB8FF', Icon: GameIcons.OrionStars, Cover: GAME_COVER_ART.OrionStars, Logo: '/game-logos/orion-stars.png' },
  { id: 4, name: 'Ultra Panda',  desc: 'Bamboo arcade rush',           accent: '#6BBF59', Icon: GameIcons.UltraPanda, Cover: GAME_COVER_ART.UltraPanda, Logo: '/game-logos/ultra-panda.png' },
  { id: 5, name: 'Panda Master', desc: 'Jade-ring skill matches',      accent: '#1B7F4D', Icon: GameIcons.PandaMaster, Cover: GAME_COVER_ART.PandaMaster, Logo: '/game-logos/panda-master.png' },
  { id: 6, name: 'Game Vault',   desc: 'Trophy-room gold classics',    accent: '#FFD700', Icon: GameIcons.GameVault, Cover: GAME_COVER_ART.GameVault, Logo: '/game-logos/game-vault.png' },
  { id: 7, name: 'vBlink',       desc: 'Crystal match madness',        accent: '#B87DFF', Icon: GameIcons.vBlink, Cover: GAME_COVER_ART.VBlink, Logo: '/game-logos/vblink.png' },
];

const StatCounter = ({ end, label, prefix = '', suffix = '', decimals = 0 }) => {
  const [count, setCount] = useState(0);
  useEffect(() => {
    let start = 0;
    const duration = 1800;
    const step = end / (duration / 16);
    const timer = setInterval(() => {
      start += step;
      if (start >= end) { setCount(end); clearInterval(timer); }
      else setCount(start);
    }, 16);
    return () => clearInterval(timer);
  }, [end]);
  const shown = decimals > 0
    ? count.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
    : Math.floor(count).toLocaleString();
  return (
    <div className="lp-stat" data-testid="stat-counter">
      <span className="lp-stat-num">{prefix}{shown}{suffix}</span>
      <span className="lp-stat-label">{label}</span>
    </div>
  );
};

/* ---------------------------------------------------------------------------
 * Live proof hooks — real numbers from /api/public/*. On ANY failure the
 * sections hide themselves: this page shows live data or nothing, never
 * placeholder figures.
 * ------------------------------------------------------------------------ */
const usePublicStats = () => {
  const [stats, setStats] = useState(null);
  const [state, setState] = useState('loading'); // loading | ready | hidden
  useEffect(() => {
    let alive = true;
    fetch(`${API}/public/stats`)
      .then((r) => { if (!r.ok) throw new Error('stats'); return r.json(); })
      .then((data) => { if (alive) { setStats(data); setState('ready'); } })
      .catch(() => { if (alive) setState('hidden'); });
    return () => { alive = false; };
  }, []);
  return { stats, state };
};

const useRecentPayouts = () => {
  const [payouts, setPayouts] = useState([]);
  const [state, setState] = useState('loading'); // loading | ready | hidden
  useEffect(() => {
    let alive = true;
    const load = () => fetch(`${API}/public/payouts/recent?limit=12`)
      .then((r) => { if (!r.ok) throw new Error('payouts'); return r.json(); })
      .then((data) => { if (alive) { setPayouts(data.payouts || []); setState('ready'); } })
      .catch(() => { if (alive) setState('hidden'); });
    load();
    const poll = setInterval(load, 60000); // fresh ovations every minute
    return () => { alive = false; clearInterval(poll); };
  }, []);
  return { payouts, state };
};

const GoldDivider = () => (
  <div className="lp-divider" aria-hidden>
    <svg viewBox="0 0 280 18" preserveAspectRatio="xMidYMid meet">
      <defs>
        <linearGradient id="div-gold" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%"   stopColor="#8B6508" stopOpacity="0" />
          <stop offset="40%"  stopColor="#FFA500" />
          <stop offset="60%"  stopColor="#FFE88A" />
          <stop offset="100%" stopColor="#8B6508" stopOpacity="0" />
        </linearGradient>
      </defs>
      <line x1="0" y1="9" x2="110" y2="9" stroke="url(#div-gold)" strokeWidth="1" />
      <line x1="170" y1="9" x2="280" y2="9" stroke="url(#div-gold)" strokeWidth="1" />
      <path d="M140 3 L146 9 L140 15 L134 9 Z" fill="url(#div-gold)" />
      <circle cx="140" cy="9" r="2" fill="#FFE88A" />
      <path d="M120 9 q6 -4 14 0 q-6 4 -14 0z" fill="url(#div-gold)" opacity=".7" />
      <path d="M160 9 q-6 -4 -14 0 q6 4 14 0z" fill="url(#div-gold)" opacity=".7" />
    </svg>
  </div>
);

const FAQ_ITEMS = [
  {
    q: 'Will I actually get paid?',
    a: 'Yes — and you don\u2019t have to take our word for it. The Standing Ovations feed on this page shows real completed payouts, latest first. Eligible winnings (gameplay wins plus winnings from free credits, minimum $50 / 5,000 credits) are paid in Bitcoin straight to your wallet or as gift cards. Redemptions of $500+ pass a manual review, then pay out. Every Bitcoin payout is an on-chain transaction you can verify yourself.',
  },
  {
    q: 'Who gives you the game credits?',
    a: 'We buy credits wholesale from a network of partner sweepstakes portals, then resell them to players. We are a retail-to-wholesale operator — we never manufacture or mint credits in-house, and we are not affiliated with any game manufacturer.',
  },
  {
    q: 'Why are purchased tokens not redeemable?',
    a: 'WAH-LAH uses a dual-currency model. Tokens you purchase are for play only and cannot be cashed out. Only credits earned through our free daily AMOE (alternative method of entry) and credits you win through gameplay are redeemable.',
  },
  {
    q: 'Are there fees on deposits or payouts?',
    a: 'We add no operator fee. Fund with BTC, LTC, or DOGE, or buy BTC in Cash App or PayPal and send it to us — any spread or network fee is charged by that provider, not by us. Redemptions of eligible credits are paid out with no operator fee.',
  },
  {
    q: 'Who owns the brands in The Bill?',
    a: 'Fire Kirin, Juwa, Orion Stars and the other platforms in our lobby are operated by independent game vendors. WAH-LAH is not the manufacturer of any of them — we are the venue that connects you to all seven behind one account.',
  },
];

const LandingPage = () => {
  const [scrolled, setScrolled] = useState(false);
  const [faqOpen, setFaqOpen] = useState(0);
  const { stats, state: statsState } = usePublicStats();
  const { payouts, state: payoutsState } = useRecentPayouts();
  const showTicker = payoutsState === 'ready' && payouts.length > 0;

  useEffect(() => {
    const handleScroll = () => setScrolled(window.scrollY > 50);
    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  return (
    <div className="lp" data-testid="landing-page">
      {/* ------------------ NAV ------------------ */}
      <nav className={`lp-nav ${scrolled ? 'lp-nav-scrolled' : ''}`} data-testid="landing-nav">
        <div className="lp-nav-inner">
          <Link to="/" className="lp-logo" data-testid="landing-logo">
            <Sparkles className="lp-logo-icon" />
            <div className="lp-logo-stack">
              <span className="lp-logo-text">WAH-LAH</span>
              <span className="lp-logo-sub">· the magic reveal ·</span>
            </div>
          </Link>
          <div className="lp-nav-links">
            <a href="#games" className="lp-nav-link" data-testid="nav-games">Games</a>
            <a href="#how" className="lp-nav-link" data-testid="nav-how">How It Works</a>
            <a href="#payments" className="lp-nav-link" data-testid="nav-payments">Payments</a>
            {payoutsState !== 'hidden' && (
              <a href="#ovations" className="lp-nav-link" data-testid="nav-ovations">Winners</a>
            )}
            <Link to="/login" className="lp-nav-signin" data-testid="nav-signin">Sign In</Link>
            <Link to="/register" className="lp-nav-cta" data-testid="nav-register">Play Free</Link>
          </div>
        </div>
      </nav>

      {/* ------------------ HERO — "The Reveal" ------------------ */}
      <section className="lp-hero" data-testid="hero-section">
        {/* atmospheric stage */}
        <div className="lp-stage-backdrop" aria-hidden />
        <div className="lp-stage-curtain lp-stage-curtain-left" aria-hidden>
          <div className="lp-curtain-fabric" />
          <div className="lp-curtain-tassel" aria-hidden />
        </div>
        <div className="lp-stage-curtain lp-stage-curtain-right" aria-hidden>
          <div className="lp-curtain-fabric" />
          <div className="lp-curtain-tassel" aria-hidden />
        </div>
        <div className="lp-spotlight" aria-hidden />
        <div className="lp-grain" aria-hidden />

        {/* gold leaf corner ornaments */}
        <svg className="lp-ornament lp-ornament-tl" viewBox="0 0 120 120" aria-hidden>
          <defs>
            <linearGradient id="orn-gold" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#FFE88A" />
              <stop offset="50%" stopColor="#FFA500" />
              <stop offset="100%" stopColor="#8B6508" />
            </linearGradient>
          </defs>
          <path d="M5 5 L40 5 M5 5 L5 40 M10 10 Q30 12 40 18 M10 10 Q12 30 18 40"
            stroke="url(#orn-gold)" strokeWidth="1.2" fill="none" />
          <path d="M20 20 q10 -6 20 0 q-4 10 -12 14 q-6 -6 -8 -14z"
            fill="url(#orn-gold)" opacity="0.85" />
          <circle cx="5" cy="5" r="2" fill="url(#orn-gold)" />
        </svg>
        <svg className="lp-ornament lp-ornament-tr" viewBox="0 0 120 120" aria-hidden>
          <path d="M115 5 L80 5 M115 5 L115 40 M110 10 Q90 12 80 18 M110 10 Q108 30 102 40"
            stroke="url(#orn-gold)" strokeWidth="1.2" fill="none" />
          <path d="M100 20 q-10 -6 -20 0 q4 10 12 14 q6 -6 8 -14z"
            fill="url(#orn-gold)" opacity="0.85" />
          <circle cx="115" cy="5" r="2" fill="url(#orn-gold)" />
        </svg>
        <svg className="lp-ornament lp-ornament-bl" viewBox="0 0 120 120" aria-hidden>
          <path d="M5 115 L40 115 M5 115 L5 80 M10 110 Q30 108 40 102 M10 110 Q12 90 18 80"
            stroke="url(#orn-gold)" strokeWidth="1.2" fill="none" />
          <circle cx="5" cy="115" r="2" fill="url(#orn-gold)" />
        </svg>
        <svg className="lp-ornament lp-ornament-br" viewBox="0 0 120 120" aria-hidden>
          <path d="M115 115 L80 115 M115 115 L115 80 M110 110 Q90 108 80 102 M110 110 Q108 90 102 80"
            stroke="url(#orn-gold)" strokeWidth="1.2" fill="none" />
          <circle cx="115" cy="115" r="2" fill="url(#orn-gold)" />
        </svg>

        <div className="lp-hero-content">
          <div className="lp-hero-left">
            <div className="lp-hero-badge" data-testid="hero-badge">
              <Gift size={14} />
              <span>100 FREE credits daily · No purchase necessary</span>
            </div>
            <h1 className="lp-hero-title">
              <span className="lp-kicker">Ladies &amp; gentlemen,</span>
              Watch your favourite games<br/>
              turn into <span className="lp-hero-gold">real Bitcoin.</span>
            </h1>
            <p className="lp-hero-desc">
              One lobby. Seven premium sweepstakes platforms. Deposit with BTC, LTC or DOGE — redeem winnings straight to your wallet. It's the <em>wah-lah</em> moment, on demand.
            </p>
            <div className="lp-hero-btns">
              <Link to="/register" className="lp-btn-primary" data-testid="hero-register-btn">
                Start Playing Free <ArrowRight size={20} />
              </Link>
              <Link to="/login" className="lp-btn-ghost" data-testid="hero-login-btn">
                Sign In
              </Link>
            </div>
            <div className="lp-hero-pills">
              <div className="lp-pill"><Zap size={14} /> Instant Deposits</div>
              <div className="lp-pill"><Shield size={14} /> Legal &amp; Compliant</div>
              <div className="lp-pill"><Bitcoin size={14} /> BTC · LTC · DOGE</div>
            </div>
          </div>

          {/* The Reveal — genie + lamp + smoke, ONE integrated scene */}
          <div className="lp-hero-reveal" aria-hidden>
            <div className="lp-reveal-smoke lp-reveal-smoke-a" />
            <div className="lp-reveal-smoke lp-reveal-smoke-b" />
            <div className="lp-reveal-smoke lp-reveal-smoke-c" />
            <div className="lp-reveal-glow" />
            <img
              src="/mascots/genie_hero.png"
              alt=""
              className="lp-reveal-genie"
              data-testid="hero-mascot"
            />
            <img
              src="/mascots/genie_lamp_static.png"
              alt=""
              className="lp-reveal-lamp"
            />
            {/* gold particles — pure CSS, no sticker edges */}
            <div className="lp-particles">
              {Array.from({ length: 14 }).map((_, i) => (
                <span key={i} className={`lp-particle lp-particle-${i % 7}`} />
              ))}
            </div>
          </div>
        </div>

        <a href="#stats" className="lp-hero-scroll" aria-label="Scroll down">
          <ChevronDown size={20} className="lp-bounce" />
        </a>
      </section>

      <MakeoverSections />

      {/* ------------------ OVATION TICKER (live, hides when empty) ------------------ */}
      {showTicker && (
        <div className="lp-ticker" data-testid="ovation-ticker" aria-label="Recent payouts">
          <div className="lp-ticker-track">
            {[...payouts, ...payouts].map((p, i) => (
              <span key={i} className="lp-ticker-item">
                <Trophy size={13} />
                {p.name} cashed out ${Number(p.amount_usd).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} in {p.method}
                <em>{timeAgo(p.paid_at)}</em>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* ------------------ STATS (live, hides if unreachable) ------------------ */}
      {statsState === 'loading' && (
        <section className="lp-stats" aria-label="Loading live stats" data-testid="stats-loading">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="lp-stat"><span className="lp-shimmer" /></div>
          ))}
        </section>
      )}
      {statsState === 'ready' && stats && (
        <section className="lp-stats" id="stats" data-testid="stats-section">
          <StatCounter end={stats.players} label="Active Players" />
          <StatCounter end={stats.paid_out_usd} label="Paid Out to Players" prefix="$" decimals={2} />
          <StatCounter end={stats.platforms} label="Game Platforms" />
          <StatCounter end={stats.payouts_count} label="Payouts Completed" />
        </section>
      )}

      {/* ------------------ GAMES ------------------ */}
      <section className="lp-games" id="games" data-testid="games-section">
        <div className="lp-section-head">
          <span className="lp-section-tag">The Bill</span>
          <h2 className="lp-section-title">Seven Acts. One Stage.</h2>
          <p className="lp-section-desc">Every game, every night. Hand-picked sweepstakes platforms, wired through one account.</p>
        </div>
        <div className="lp-games-grid">
          {GAME_PLATFORMS.map((game, idx) => {
            const Icon = game.Icon;
            const Cover = game.Cover;
            const Logo = game.Logo;
            return (
              <div
                key={game.id}
                className="lp-game-card"
                style={{ animationDelay: `${idx * 0.08}s`, '--accent': game.accent }}
                data-testid={`game-card-${game.id}`}
              >
                <div className="lp-game-halo" aria-hidden />
                <div className="lp-game-cover">
                  <img className="lp-game-logo" src={Logo} alt={game.name} loading="lazy"
                    onError={(e) => { e.target.style.display = 'none'; }} />
                  <div className="lp-logo-fallback" data-svg={Logo}>
                    <Cover />
                  </div>
                  <div className="lp-cover-badge" style={{ background: `linear-gradient(135deg, ${game.accent}, #00000055)` }}>
                    <Icon />
                  </div>
                </div>
                <h3 className="lp-game-name">{game.name}</h3>
                <p className="lp-game-desc">{game.desc}</p>
                <div className="lp-game-status">
                  <span className="lp-game-dot" />
                  On the bill now
                </div>
              </div>
            );
          })}
        </div>
        <div className="lp-games-cta">
          <Link to="/register" className="lp-btn-primary" data-testid="games-register-btn">
            Create Account &amp; Play <ArrowRight size={18} />
          </Link>
        </div>
      </section>

      <GoldDivider />

      {/* ------------------ HOW IT WORKS ------------------ */}
      <section className="lp-how" id="how" data-testid="how-section">
        <div className="lp-section-head">
          <span className="lp-section-tag">Behind the Curtain</span>
          <h2 className="lp-section-title">How WAH-LAH Works</h2>
          <p className="lp-section-desc">Four moves. No sleight of hand.</p>
        </div>
        <div className="lp-steps">
          {[
            { num: '01', title: 'Claim Free Credits', desc: 'Pick up 100 free credits every 24 hours — no purchase necessary. Required by law. Encouraged by us.', Icon: Gift },
            { num: '02', title: 'Purchase Tokens',    desc: 'Top up with Bitcoin. Every purchase ships with matched bonus Game Credits.', Icon: CreditCard },
            { num: '03', title: 'Play the Bill',      desc: 'Seven premium platforms — Fire Kirin, Juwa, Orion Stars and more — one login.', Icon: Gamepad2 },
            { num: '04', title: 'Cash Out in BTC',    desc: 'Redeem winnings straight to your Bitcoin or Lightning wallet. Fast, clean, final.', Icon: Bitcoin },
          ].map((step, idx) => (
            <div key={idx} className="lp-step" style={{ animationDelay: `${idx * 0.12}s` }} data-testid={`step-${idx + 1}`}>
              <div className="lp-step-num">{step.num}</div>
              <div className="lp-step-icon"><step.Icon size={24} /></div>
              <h3 className="lp-step-title">{step.title}</h3>
              <p className="lp-step-desc">{step.desc}</p>
            </div>
          ))}
        </div>
      </section>

      <GoldDivider />

      {/* ------------------ PAYMENTS ------------------ */}
      <section className="lp-payments" id="payments" data-testid="payments-section">
        <div className="lp-payments-inner">
          <div className="lp-payments-text">
            <span className="lp-section-tag">The Till</span>
            <h2 className="lp-section-title">Deposit with BTC, LTC or DOGE.</h2>
            <p className="lp-section-desc">
              Secure, discreet, no card processor middleman. Credits land the moment your payment confirms on-chain.
            </p>
            <div className="lp-payment-methods">
              <div className="lp-payment-card" data-testid="payment-crypto">
                <div className="lp-payment-icon lp-payment-icon-btc"><Bitcoin size={22} /></div>
                <div>
                  <h4>Bitcoin (BTC)</h4>
                  <p>On-chain Bitcoin · 1 confirmation</p>
                </div>
              </div>
            </div>
          </div>
          <div className="lp-payments-stage" aria-hidden>
            <div className="lp-payments-glow" />
            <img src="/mascots/genie_pointing.png" alt="" className="lp-payments-mascot" data-testid="payments-mascot" />
          </div>
        </div>
      </section>

      <GoldDivider />

      <section className="lp-section lp-deposit-steps-section"><div className="lp-section-head"><span className="lp-eyebrow">Deposit steps</span><h2>Buy it. Send it. <em>Play it.</em></h2><p>BTC, LTC and DOGE go straight to your Wah-Lah address. Cash App and PayPal are buy-and-send: buy the coin there first, then send it to us.</p></div><div className="lp-deposit-methods"><span>₿ BTC</span><span>Ł LTC</span><span>Ð DOGE</span><span>Cash App · buy &amp; send</span><span>PayPal · buy &amp; send</span></div><div className="lp-steps"><div className="lp-step"><span className="lp-step-num">1</span><h3 className="lp-step-title">Pick your coin</h3><p className="lp-step-desc">Choose BTC, LTC or DOGE in Deposit. No crypto yet? Buy it inside Cash App or PayPal.</p></div><div className="lp-step"><span className="lp-step-num">2</span><h3 className="lp-step-title">Send to the matching address</h3><p className="lp-step-desc">Copy the address for that exact coin — BTC to BTC, LTC to LTC, DOGE to DOGE — and send from your wallet, Cash App or PayPal.</p></div><div className="lp-step"><span className="lp-step-num">3</span><h3 className="lp-step-title">Credits appear</h3><p className="lp-step-desc">Once the network confirms, your balance updates and the Seven Acts are yours. Fees are shown before you confirm.</p></div></div></section>{/* ------------------ TRUST ------------------ */}
      <section className="lp-trust" data-testid="trust-section">
        <div className="lp-section-head">
          <span className="lp-section-tag">Why WAH-LAH?</span>
          <h2 className="lp-section-title">Built for players. Run like a theatre.</h2>
        </div>
        <div className="lp-trust-grid">
          {[
            { Icon: Shield,  title: 'Legal & Compliant', desc: 'AMOE-backed daily credits keep every state legal. Geoblock + KYC gates run on every redemption.' },
            { Icon: Zap,     title: 'Instant Credits',        desc: 'Payment confirmed, credits delivered. No queues, no waiting-rooms.' },
            { Icon: Bitcoin, title: 'Bitcoin Payouts',        desc: 'Winnings out-the-door in BTC or Lightning — straight to your wallet.' },
            { Icon: Lock,    title: 'Secure Platform',        desc: 'JWT cookies, bcrypt hashes, brute-force lockout, encrypted secrets at rest.' },
            { Icon: Users,   title: 'Founding Community',      desc: 'Our founding players across 7 premium platforms. One account unlocks the whole bill.' },
            { Icon: Clock,   title: '24/7 Availability',      desc: 'Play when you want. Claim credits daily. Support always on call.' },
          ].map((item, idx) => (
            <div key={item.title} className="lp-trust-card" style={{ animationDelay: `${idx * 0.08}s` }} data-testid={`trust-card-${idx}`}>
              <div className="lp-trust-icon"><item.Icon size={22} /></div>
              <h3>{item.title}</h3>
              <p>{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ------------------ STANDING OVATIONS (live payout proof) ------------------ */}
      {payoutsState !== 'hidden' && (
        <section className="lp-ovations" id="ovations" data-testid="ovations-section">
          <div className="lp-section-head">
            <span className="lp-section-tag">Encore, Encore</span>
            <h2 className="lp-section-title">Standing Ovations</h2>
            <p className="lp-section-desc">
              Real payouts to real players, latest first. Proof beats promises.
            </p>
          </div>
          {payoutsState === 'loading' && (
            <div className="lp-ovations-grid" aria-label="Loading recent payouts">
              {[0, 1, 2].map((i) => (
                <div key={i} className="lp-ovation-card"><span className="lp-shimmer lp-shimmer-block" /></div>
              ))}
            </div>
          )}
          {payoutsState === 'ready' && payouts.length > 0 && (
            <div className="lp-ovations-grid">
              {payouts.slice(0, 6).map((p, idx) => (
                <div key={idx} className="lp-ovation-card" data-testid={`ovation-card-${idx}`}>
                  <div className="lp-ovation-top">
                    <span className="lp-ovation-avatar" aria-hidden>
                      {p.name ? p.name.charAt(0).toUpperCase() : '?'}
                    </span>
                    <div className="lp-ovation-who">
                      <strong>{p.name}</strong>
                      <span>{timeAgo(p.paid_at)}</span>
                    </div>
                    <span className="lp-ovation-badge">
                      {p.method === 'BTC' ? <Bitcoin size={13} /> : <Gift size={13} />}
                      {p.method}
                    </span>
                  </div>
                  <div className="lp-ovation-amount">
                    ${Number(p.amount_usd).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </div>
                  <div className="lp-ovation-paid">
                    <BadgeCheck size={14} /> Paid out
                  </div>
                </div>
              ))}
            </div>
          )}
          {payoutsState === 'ready' && payouts.length === 0 && (
            <div className="lp-ovations-empty" data-testid="ovations-empty">
              <Trophy size={28} />
              <h3>The stage is set. The first ovation goes to&hellip;</h3>
              <p>No payouts yet — this feed only ever shows real completed payouts, so it starts honest and empty. Be the first name in lights.</p>
              <Link to="/register" className="lp-btn-primary" data-testid="ovations-register-btn">
                Claim 100 Free Credits <ArrowRight size={18} />
              </Link>
            </div>
          )}
        </section>
      )}

      <GoldDivider />

      {/* ------------------ FAQ ------------------ */}
      <section className="lp-faq" id="faq" data-testid="faq-section">
        <div className="lp-section-head">
          <span className="lp-section-tag">Straight Answers</span>
          <h2 className="lp-section-title">Frequently Asked Questions</h2>
          <p className="lp-section-desc">No sleight of hand here — how credits work, where they come from, and what the fees really are.</p>
        </div>
        <div className="lp-faq-list">
          {FAQ_ITEMS.map((item, idx) => (
            <div key={idx} className={`lp-faq-item ${faqOpen === idx ? 'lp-faq-open' : ''}`} data-testid={`faq-item-${idx}`}>
              <button
                type="button"
                className="lp-faq-q"
                aria-expanded={faqOpen === idx}
                onClick={() => setFaqOpen(faqOpen === idx ? -1 : idx)}
              >
                <span>{item.q}</span>
                <ChevronDown size={18} className="lp-faq-chevron" />
              </button>
              <div className="lp-faq-a">
                <p>{item.a}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* ------------------ CTA — final reveal ------------------ */}
      <section className="lp-cta" data-testid="cta-section">
        <div className="lp-cta-stage" aria-hidden>
          <div className="lp-cta-spot" />
          <img src="/mascots/genie_small_peek.png" alt="" className="lp-cta-peek" />
        </div>
        <div className="lp-cta-inner">
          <h2>Ready for the reveal?</h2>
          <p>Create your free account, claim 100 credits on the spot, and meet the Genie on stage.</p>
          <Link to="/register" className="lp-btn-primary lp-btn-lg" data-testid="cta-register-btn">
            Get Started Free <ArrowRight size={22} />
          </Link>
          <span className="lp-cta-note">Must be 21+ to play. Terms apply.</span>
        </div>
      </section>

      {/* ------------------ FOOTER ------------------ */}
      <footer className="lp-footer" data-testid="landing-footer">
        <div className="lp-footer-inner">
          <div className="lp-footer-brand">
            <Sparkles size={24} className="lp-footer-icon" />
            <span className="lp-footer-name">WAH-LAH</span>
            <p className="lp-footer-tagline">The magic reveal · Premium sweepstakes</p>
            <p className="lp-footer-owner">Founded and operated by Justin Smith</p>
            <p className="lp-footer-company">A Wala Industries company</p>
          </div>
          <div className="lp-footer-links">
            <div className="lp-footer-col">
              <h4>Platform</h4>
              <Link to="/register">Create Account</Link>
              <Link to="/login">Sign In</Link>
              <a href="#games">Games</a>
            </div>
            <div className="lp-footer-col">
              <h4>Legal</h4>
              <a href="/api/legal/terms" target="_blank" rel="noreferrer">Terms of Service</a>
              <a href="/api/legal/privacy" target="_blank" rel="noreferrer">Privacy Policy</a>
              <a href="/api/legal/responsible-gaming" target="_blank" rel="noreferrer">Responsible Gaming</a>
            </div>
            <div className="lp-footer-col">
              <h4>Support</h4>
              <Link to="/login">Help Center</Link>
              <span>support@wah-lah.com</span>
            </div>
          </div>
        </div>
        <div className="lp-footer-bottom">
          <p>© WAH-LAH. Must be 21+ to participate. No purchase necessary. Void where prohibited.</p>
          <p>National Problem Gambling Helpline: 1-800-GAMBLER</p>
        </div>
      </footer>
    </div>
  );
};

export default LandingPage;
