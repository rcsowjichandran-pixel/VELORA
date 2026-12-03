import { useEffect, useRef, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';

export function supportEmail(email) {
  return email && email.toLowerCase() !== 'hello@example.com' ? email : '';
}

export function StoreCallLink({ phone, className }) {
  const [clicked, setClicked] = useState(false);
  const target = phone?.replace(/[^+\d]/g, '');
  if (!target) return null;
  return <div className="store-call">
    <a className={className} href={`tel:${target}`} onClick={() => setClicked(true)}>Call {phone}</a>
    <p className="contact-feedback" role="status">
      {clicked && 'Opening your dialer. If it does not open, dial the number on your phone.'}
    </p>
  </div>;
}

export function StoreIcon({ name }) {
  const paths = {
    heart: <path d="M20.8 8.8c0 4.4-8.8 9.8-8.8 9.8S3.2 13.2 3.2 8.8A4.6 4.6 0 0 1 12 6.9a4.6 4.6 0 0 1 8.8 1.9Z" />,
    botanicalChat: <>
      <path d="M20.5 11.5a8.4 8.4 0 0 1-8.4 8.4 8.5 8.5 0 0 1-3.7-.9L4 20.5l1.3-4.5A8.4 8.4 0 1 1 20.5 11.5Z" />
      <path d="M9 15c0-4 2.1-6.4 6.4-7.3.2 4.4-1.9 6.8-5.4 6.7m-.7.9 3.5-3.6" />
    </>,
    account: <>
      <circle cx="12" cy="8" r="3.5" />
      <path d="M4.5 20a7.5 7.5 0 0 1 15 0" />
    </>,
    cart: <>
      <path d="M3 4h2l2.3 11.1a2 2 0 0 0 2 1.6h8.4a2 2 0 0 0 1.9-1.4L21 9H6" />
      <circle cx="10" cy="20" r="1.1" />
      <circle cx="18" cy="20" r="1.1" />
    </>,
  };

  return <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
    {paths[name]}
  </svg>;
}

function HeaderBubbles() {
  return <span className="header-bubbles" aria-hidden="true">
    {Array.from({length: 6}, (_, index) => <i key={index}/>)}
  </span>;
}

function HeaderTextLink({ to, end, children }) {
  return <NavLink className="nav-bubble-link" to={to} end={end}>
    <span className="nav-label">{children}</span><HeaderBubbles/>
  </NavLink>;
}

export function StoreHeader({ brand, auth, bagCount, wishlistCount }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const location = useLocation();
  const isHome = location.pathname === '/';
  const menuButton = useRef(null);

  useEffect(() => setMenuOpen(false), [location.key]);
  useEffect(() => {
    if (!isHome) return;
    const update = () => setScrolled(window.scrollY > 12);
    update();
    window.addEventListener('scroll', update, { passive: true });
    return () => window.removeEventListener('scroll', update);
  }, [isHome]);

  return (
    <div className={`store-header${isHome ? ' store-header-home' : ''}${isHome && !scrolled && !menuOpen ? ' over-hero' : ''}`}>
      <a className="skip-link" href="#store-main">Skip to content</a>
      <header onKeyDown={event => {
        if (event.key === 'Escape' && menuOpen) {
          setMenuOpen(false);
          menuButton.current?.focus();
        }
      }}>
        <button ref={menuButton} type="button" className="menu-toggle" aria-expanded={menuOpen}
          aria-controls="store-nav" onClick={() => setMenuOpen(open => !open)}>
          {menuOpen ? 'Close' : 'Menu'}
        </button>
        <nav id="store-nav" className={menuOpen ? 'is-open' : undefined} aria-label="Main navigation">
          <HeaderTextLink to="/" end>Home</HeaderTextLink>
          <HeaderTextLink to="/shop">Shop</HeaderTextLink>
          <HeaderTextLink to="/about">About</HeaderTextLink>
          <HeaderTextLink to="/contact">Contact</HeaderTextLink>
          <HeaderTextLink to="/blog">Blog</HeaderTextLink>
        </nav>
        <Link className="brand" to="/">
          <span className="navbar-brand-mark" aria-hidden="true">
            <img src="/images/velora-beauty-logo.png" alt="" width="1254" height="1254"/>
          </span>
          <span>{brand}</span>
        </Link>
        <div className="store-actions" aria-label="Shopping and account">
          <HeaderTextLink to="/skin-quiz">Skin Quiz</HeaderTextLink>
          <NavLink className="icon-link wishlist-link" to="/wishlist" aria-label={`Wishlist, ${wishlistCount} saved products`}>
            <StoreIcon name="heart"/>
            <HeaderBubbles/>
            {wishlistCount > 0 && <span className="bag-count" aria-hidden="true">{wishlistCount}</span>}
          </NavLink>
          <NavLink className="icon-link" to={auth ? '/account' : '/login'} aria-label={auth ? 'My account and orders' : 'Login'}>
            <StoreIcon name="account"/>
            <HeaderBubbles/>
          </NavLink>
          <NavLink className="icon-link bag-link" to="/cart" aria-label={`Cart, ${bagCount} items`}>
            <StoreIcon name="cart"/><span className="bag-count" aria-hidden="true">{bagCount}</span>
            <HeaderBubbles/>
          </NavLink>
        </div>
      </header>
    </div>
  );
}

export function ChatLauncher({ onClick }) {
  return <button type="button" className="chat-launcher" onClick={onClick} aria-label="Open the Velora chatbot" title="Ask Velora">
    <StoreIcon name="botanicalChat"/>
    <span>Ask Velora</span>
  </button>;
}

export function Reveal({ children, className = '', rise = false, as: Tag = 'section', ...props }) {
  const section = useRef(null);

  useEffect(() => {
    const element = section.current;
    if (!('IntersectionObserver' in window) || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    if (rise) {
      const items = element.querySelectorAll('[data-rise]');
      const observer = new IntersectionObserver(entries => {
        entries.forEach(entry => {
          if (entry.isIntersecting && entry.intersectionRatio >= .12) {
            entry.target.classList.remove('rise-pending');
            observer.unobserve(entry.target);
          }
        });
      }, { threshold: .12, rootMargin: '0px 0px -6% 0px' });
      items.forEach(item => {
        item.classList.add('rise-pending');
        observer.observe(item);
      });
      return () => {
        observer.disconnect();
        items.forEach(item => item.classList.remove('rise-pending'));
      };
    }
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        element.classList.add('entered');
        observer.disconnect();
      }
    }, { threshold: 0.12 });
    observer.observe(element);
    return () => observer.disconnect();
  }, [rise]);

  return <Tag ref={section} className={`reveal ${className}`} {...props}>{children}</Tag>;
}
