import React, { useState } from 'react';
import './MakeoverSections.css';

// Dark purple/gold makeover presentation for Justin's existing Genie.
// Mascot images are unchanged: genie_hero / genie_pointing / genie_small_peek.
// Framing, glow and layout only -- no new character.
const API_BASE = 'https://api.wah-lah.com/api';

export default function MakeoverSections({ onLogin }) {
  const [status, setStatus] = useState('');
  const [busy, setBusy] = useState(false);

  async function claimFreePlay() {
    setBusy(true);
    setStatus('');
    try {
      const res = await fetch(`${API_BASE}/user/claim-free-play`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setStatus(
          data.already_claimed
            ? 'Your $10 free play was already claimed. wah-lah!'
            : 'wah-lah! $10 free play (1,000 credits) is in your account.'
        );
      } else if (res.status === 401 && onLogin) {
        setStatus('Log in and verify your account to claim.');
        onLogin();
      } else {
        setStatus(data.detail || 'Free play is for verified players with a $10 deposit.');
      }
    } catch (e) {
      setStatus('Could not reach the Genie. Please try again.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="makeover">
      <section className="makeover-hero">
        <div className="makeover-hero-copy">
          <p className="makeover-eyebrow">wah-lah! The Genie has a new glow</p>
          <h2>$10 Free Play, conjured just for you</h2>
          <p>
            Same Justin Genie, new dark purple and gold stage. Verified players
            with a $10 deposit can claim 1,000 credits of free play, one time.
          </p>
          <button className="makeover-cta" onClick={claimFreePlay} disabled={busy}>
            {busy ? 'Conjuring...' : 'Claim $10 Free Play'}
          </button>
          {status && <p className="makeover-status" role="status">{status}</p>}
          <p className="makeover-terms">
            Verified accounts only. $10 deposit required. 20,000-credit
            playthrough applies. Free-play cashout capped at $25.
          </p>
        </div>
        <div className="makeover-mascot-frame makeover-mascot-hero">
          <img src="/mascots/genie_hero.png" alt="Justin the Genie" />
        </div>
      </section>

      <section className="makeover-steps">
        <div className="makeover-card">
          <div className="makeover-mascot-frame makeover-mascot-small">
            <img src="/mascots/genie_pointing.png" alt="Justin the Genie pointing the way" />
          </div>
          <h3>1. Verify + deposit $10</h3>
          <p>Confirm it is you, make a $10 deposit, and the lamp is yours to rub.</p>
        </div>
        <div className="makeover-card">
          <div className="makeover-mascot-frame makeover-mascot-small">
            <img src="/mascots/genie_small_peek.png" alt="Justin the Genie peeking in" />
          </div>
          <h3>2. Claim 1,000 credits</h3>
          <p>One claim per player. Play through 20,000 credits to unlock cashout.</p>
        </div>
        <div className="makeover-card makeover-card-gold">
          <h3>3. Cash out up to $25</h3>
          <p>Free-play winnings redeem up to the $25 cap once playthrough is complete.</p>
          <button className="makeover-cta makeover-cta-ghost" onClick={claimFreePlay} disabled={busy}>
            Claim Free Play
          </button>
        </div>
      </section>
    </div>
  );
}
