import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { createPortal } from 'react-dom';
import { api, errorText } from './services/api';
import { Reveal, StoreCallLink } from './Storefront';

const cartDragType = 'application/x-velora-product';

export function HeroTicker({ text }) {
  const [paused, setPaused] = useState(false);
  const phrases = text?.split(/\r?\n/).map(line => line.trim()).filter(Boolean) || [];
  if (!phrases.length) return null;
  const moving = phrases.length > 1;

  return <div className="hero-ticker" data-paused={paused} role="region" aria-label="Explore Velora">
    <div className="ticker-window">
      <div className={`ticker-track${moving ? ' ticker-loop' : ''}`}>
        {Array.from({length: moving ? 2 : 1}, (_, copy) => (
          <ul className="ticker-group" key={copy} aria-hidden={copy ? true : undefined}>
            {phrases.map((phrase, index) => <li key={index}>
              <span>{phrase}</span>
              {moving && <span className="ticker-star" aria-hidden="true">✦</span>}
            </li>)}
          </ul>
        ))}
      </div>
    </div>
    {moving && <button className="ticker-toggle" type="button"
      aria-label={paused ? 'Play text ticker' : 'Pause text ticker'} onClick={() => setPaused(value => !value)}>
      <span aria-hidden="true">{paused ? '▶' : '⏸'}</span>
    </button>}
  </div>;
}

export function ProductRail({ products, image, fallback, money, onAdd, cart, basket }) {
  const viewport = useRef(null);
  const firstGroup = useRef(null);
  const [playing, setPlaying] = useState(() => !window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const [basketVisible, setBasketVisible] = useState(false);
  const hasProducts = products.length > 0;

  useEffect(() => {
    if (!hasProducts) return;
    const observer = new IntersectionObserver(([entry]) =>
      setBasketVisible(entry.isIntersecting && entry.intersectionRatio >= .25),
    { rootMargin: '-104px 0px 0px', threshold: .25 });
    observer.observe(viewport.current);
    return () => observer.disconnect();
  }, [hasProducts]);

  useEffect(() => {
    if (!playing || products.length < 2) return;
    const scroller = viewport.current;
    let position = scroller.scrollLeft;
    let previous;
    let frame;
    function advance(now) {
      const groupWidth = firstGroup.current?.offsetWidth;
      const maxScroll = scroller.scrollWidth - scroller.clientWidth;
      if (groupWidth && maxScroll > 0 && previous !== undefined) {
        if (Math.abs(scroller.scrollLeft - position) > 1) position = scroller.scrollLeft;
        position += Math.min(now - previous, 64) * .034;
        if (position >= Math.min(groupWidth, maxScroll)) position = 0;
        scroller.scrollLeft = position;
      }
      previous = now;
      frame = requestAnimationFrame(advance);
    }
    frame = requestAnimationFrame(advance);
    return () => cancelAnimationFrame(frame);
  }, [playing, products.length]);

  if (!products.length) return null;
  function move(direction) {
    const scroller = viewport.current;
    const firstCard = firstGroup.current.firstElementChild;
    const spacing = parseFloat(getComputedStyle(firstCard).marginInlineEnd) || 0;
    scroller.scrollLeft += direction * (firstCard.getBoundingClientRect().width + spacing);
  }

  return (
    <div className="hero-rail" data-playing={playing && products.length > 1} role="region" aria-label="Shop the Velora edit">
      {products.length > 1 && <div className="rail-controls">
        <button type="button" onClick={() => move(-1)} aria-label="Previous carousel products">‹</button>
        <button type="button" aria-label={playing ? 'Pause carousel' : 'Play carousel'} onClick={() => setPlaying(value => !value)}>
          <span aria-hidden="true">{playing ? '⏸' : '▶'}</span>
        </button>
        <button type="button" onClick={() => move(1)} aria-label="Next carousel products">›</button>
      </div>}
      <div ref={viewport} className="rail-viewport" tabIndex={0} aria-label="Product images, names and prices">
        <div className="rail-track">
          {(products.length > 1 ? [0, 1, 2] : [0]).map(copy => (
            <div key={copy} ref={copy === 0 ? firstGroup : undefined} className="rail-group" aria-hidden={copy ? true : undefined}>
              {products.map((product, index) => (
                <article className="rail-card" key={product.id}>
                  <Link tabIndex={copy ? -1 : undefined} to={`/product/${product.id}`}
                    draggable={(cart[product.id] || 0) < product.stock}
                    onDragStart={event => {
                      event.dataTransfer.setData(cartDragType, String(product.id));
                      event.dataTransfer.effectAllowed = 'copy';
                    }}>
                    <div className="rail-photo">
                      <div className="rail-spin" style={{ animationDelay: `${index * -.28}s` }}>
                        <img src={image(product)} alt="" draggable={false} onError={fallback} />
                        <img className="rail-photo-reverse" src={image(product)} alt="" draggable={false} onError={fallback} />
                      </div>
                    </div>
                    <span>{product.name}</span><strong>{money(product.price)}</strong>
                  </Link>
                  <button type="button" tabIndex={copy ? -1 : undefined} disabled={(cart[product.id] || 0) >= product.stock}
                    aria-label={`Add ${product.name} to cart`} onClick={() => onAdd(product.id)}>+</button>
                </article>
              ))}
            </div>
          ))}
        </div>
      </div>
      {basketVisible && createPortal(basket, document.body)}
    </div>
  );
}

export function CartBasket({ products, cart, onAdd, money, message }) {
  const [over, setOver] = useState(false);
  const count = Object.values(cart).reduce((total, quantity) => total + quantity, 0);
  const subtotal = products.reduce((total, product) => total + product.price * (cart[product.id] || 0), 0);
  return <div className={`cart-basket ${over ? 'drop-active' : ''}`}
    onDragOver={event => {
      if (!event.dataTransfer.types.includes(cartDragType)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'copy';
      setOver(true);
    }}
    onDragLeave={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOver(false); }}
    onDrop={event => {
      event.preventDefault();
      setOver(false);
      const id = event.dataTransfer.getData(cartDragType);
      if (id) onAdd(Number(id));
    }}>
    <div className="basket-visual" aria-hidden="true"><span>{count} in your basket</span></div>
    <div className="basket-summary">
      <span>Subtotal</span><strong>{money(subtotal)}</strong>
      <Link className="button" to="/cart">View cart · {count}</Link>
    </div>
    <p>Drag a product into the basket, or use its add button.</p>
    <span className="basket-status" role="status">{message}</span>
  </div>;
}

export function EditorialStory({ block, fallback }) {
  const [flipped, setFlipped] = useState(false);
  const [paused, setPaused] = useState(false);
  const [reduceMotion, setReduceMotion] = useState(() => window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const portrait = useRef(null);
  const imageUrl = block?.image_url;

  useEffect(() => {
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setReduceMotion(preference.matches);
    preference.addEventListener('change', update);
    return () => preference.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    const card = portrait.current;
    if (!card || paused || reduceMotion || !('IntersectionObserver' in window)) return;

    let timer;
    let visible = false;
    const schedule = () => {
      window.clearTimeout(timer);
      if (visible && !document.hidden) {
        timer = window.setTimeout(() => setFlipped(value => !value), 4000);
      }
    };
    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.intersectionRatio >= 0.25;
      schedule();
    }, { threshold: 0.25 });
    observer.observe(card);
    document.addEventListener('visibilitychange', schedule);

    return () => {
      window.clearTimeout(timer);
      observer.disconnect();
      document.removeEventListener('visibilitychange', schedule);
    };
  }, [imageUrl, flipped, paused, reduceMotion]);

  if (!block) return null;
  return <Reveal className="editorial-story" rise>
    {imageUrl && <div className="story-portrait" ref={portrait} data-rise>
      <button className="story-flip" type="button" aria-pressed={flipped} aria-label="Show the Velora collection image"
        onClick={() => setFlipped(value => !value)}>
        <span className="story-flip-inner" aria-hidden="true">
          <span className="story-flip-face">
            <img src={imageUrl} alt="" loading="lazy" onError={fallback} />
            <span className="story-flip-label">Flip to collection <span>↻</span></span>
          </span>
          <span className="story-flip-face story-flip-back">
            <img src="/images/collection.webp" alt="" loading="lazy" />
            <span className="story-flip-label">Back to portrait <span>↶</span></span>
          </span>
        </span>
      </button>
      {!reduceMotion && 'IntersectionObserver' in window && <button className="story-flip-autoplay" type="button"
        aria-label={paused ? 'Resume automatic image flip' : 'Pause automatic image flip'}
        onClick={() => setPaused(value => !value)}>
        <span aria-hidden="true">{paused ? '▶' : '⏸'}</span>
      </button>}
    </div>}
    <div className="story-copy" data-rise><h2>{block.heading}</h2><p>{block.body}</p><Link className="button" to="/about">Our story</Link></div>
  </Reveal>;
}

export function CommunityReviews({ site, products, image, fallback }) {
  const [paused, setPaused] = useState(false);
  if (!site.reviews?.length) return null;
  const catalog = new Map(products.map(product => [product.id, product]));
  const split = Math.ceil(site.reviews.length / 2);
  const rows = site.reviews.length > 3 ? [site.reviews.slice(0, split), site.reviews.slice(split)] : [site.reviews];
  return <Reveal className="community" rise data-paused={paused}>
    <div className="review-heading" data-rise>
      <h2>{site.reviews_heading}</h2>
      {site.reviews.length > 1 && <button type="button" className="ticker-toggle review-toggle"
        aria-label={paused ? 'Play review rows' : 'Pause review rows'} onClick={() => setPaused(value => !value)}>
        <span aria-hidden="true">{paused ? '▶' : '⏸'}</span>
      </button>}
    </div>
    {rows.map((row, index) => <div className="review-row" data-rise key={index} role="region" tabIndex={0} aria-label={`Product reviews, row ${index + 1}`}>
      <div className={`review-track${row.length > 1 ? ' review-loop' : ''}${index % 2 ? ' review-reverse' : ''}`}>
       {Array.from({length: row.length > 1 ? 2 : 1}, (_, copy) => <div className="review-group" key={copy} aria-hidden={copy ? true : undefined}>
        {row.map(review => {
        const product = catalog.get(review.product);
        return <article key={review.id}>
          <span className="review-stars" role="img" aria-label={`${review.rating} out of 5 stars`}>{'★'.repeat(review.rating)}{'☆'.repeat(5 - review.rating)}</span>
          <blockquote>{review.text}</blockquote>
          <div className="review-byline">
            <strong>{review.display_name}</strong>
            {review.is_demo && <span>Fictional sample review</span>}
            <Link tabIndex={copy ? -1 : undefined} to={`/product/${review.product}`}>
              {product && <img src={image(product)} alt="" loading="lazy" onError={fallback}/>}
              {review.product_name}
            </Link>
          </div>
        </article>;
        })}
       </div>)}
      </div>
    </div>)}
  </Reveal>;
}

export function StoreQuestions({ site }) {
  if (!site.faqs?.length) return null;
  return <Reveal className="store-faq" rise>
    <div data-rise><h2>{site.faq_heading}</h2><Link to="/contact">Contact us</Link></div>
    <div data-rise>{site.faqs.map(item => <details key={item.id}>
      <summary>{item.question}</summary><p>{item.answer}</p>
    </details>)}</div>
  </Reveal>;
}

export function Newsletter({ block, fallback }) {
  const [status, setStatus] = useState('');
  const [pending, setPending] = useState(false);
  if (!block) return null;

  async function subscribe(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setPending(true);
    setStatus('');
    try {
      const { data } = await api.post('newsletter/', { email: new FormData(form).get('email') });
      setStatus(data.message);
      form.reset();
    } catch (error) {
      const data = error.response?.data;
      setStatus(data?.detail || data?.email?.[0] || 'Could not complete the signup. Please try again.');
    } finally {
      setPending(false);
    }
  }

  return <Reveal className="newsletter" rise>
    <div data-rise>
      <h2>{block.heading}</h2><p>{block.body}</p>
      <form onSubmit={subscribe}>
        <label htmlFor="newsletter-email">Email address</label>
        <div className="newsletter-fields">
          <input id="newsletter-email" type="email" name="email" autoComplete="email" required maxLength={254} />
          <button disabled={pending}>{pending ? 'Subscribing…' : 'Subscribe'}</button>
        </div>
      </form>
      <p className="submission-status" role="status">{status}</p>
    </div>
    {block.image_url && <div className="newsletter-photo" data-rise>
      <img src={block.image_url} alt="" loading="lazy" onError={fallback} />
    </div>}
  </Reveal>;
}

export function ReviewForm({ productId }) {
  const [status, setStatus] = useState('');
  const [pending, setPending] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const form = event.currentTarget;
    setPending(true);
    setStatus('');
    try {
      const { data } = await api.post(`products/${productId}/reviews/`, Object.fromEntries(new FormData(form)));
      setStatus(data.message);
      form.reset();
    } catch (error) {
      setStatus(errorText(error));
    } finally {
      setPending(false);
    }
  }
  return <section className="review-form">
    <details>
      <summary>Write a product review</summary>
      <form onSubmit={submit}>
        <label>Public display name<input name="display_name" required maxLength={80} /></label>
        <label>Rating<select name="rating" defaultValue="" required>
          <option value="" disabled>Select a rating</option>
          {[5, 4, 3, 2, 1].map(rating => <option key={rating} value={rating}>{rating} / 5</option>)}
        </select></label>
        <label>Your review<textarea name="text" rows={4} maxLength={1200} required /></label>
        <button disabled={pending}>{pending ? 'Submitting…' : 'Submit for approval'}</button>
      </form>
      <p role="status">{status}</p>
    </details>
  </section>;
}

export function StoreFooter({ site, fallback }) {
  const block = site.editorial?.footer;
  const brand = site.brand || 'Velora Beauty';
  const location = useLocation();
  const links = site.footer_links || [];
  const sections = [['shop', 'Shop'], ['help', 'Help']];
  const social = links.filter(link => link.group === 'social');

  function internalLink(destination, label, className) {
    return <Link className={className} to={destination} onClick={() => {
      if (destination === location.pathname + location.search) window.scrollTo({ top: 0, behavior: 'instant' });
    }}>{label}</Link>;
  }

  function renderLink({ destination, label }) {
    if (/^https:\/\//i.test(destination)) return <a href={destination} target="_blank" rel="noopener noreferrer">{label}</a>;
    if (destination.startsWith('/') && !destination.startsWith('//')) return internalLink(destination, label);
    return null;
  }

  return <Reveal as="footer" className="store-footer" rise>
    <div className="footer-grid" data-rise>
      <div className="footer-brand">
        <div className="footer-social" aria-label="Social and email links">
          {social.map(({id,label,destination}) => {
            if (!/^https:\/\//i.test(destination)) return null;
            const platform = label.toLowerCase();
            const icon = ['instagram','facebook','youtube','tiktok'].includes(platform) ? platform : 'external';
            return <a key={id} href={destination} target="_blank" rel="noopener noreferrer" aria-label={label} title={label}>
              <span className={`footer-icon footer-icon-${icon}`} aria-hidden="true"/>
            </a>;
          })}
          {internalLink('/contact#email-support', <><span className="footer-icon footer-icon-mail" aria-hidden="true"/><span className="sr-only">Email Velora</span></>)}
        </div>
        {internalLink('/', <img src="/images/velora-beauty-logo.png" alt={brand} width="1254" height="1254" loading="lazy"/>, 'footer-brand-logo')}
        {block?.heading && <h2>{block.heading}</h2>}
        {block?.body && <p>{block.body}</p>}
        <StoreCallLink phone={site.contact_phone} className="contact-email"/>
      </div>
      {sections.map(([group, title]) => <div key={group} className="footer-links" aria-label={`${title} links`}>
        <h3>{title}</h3>
        {links.filter(link => link.group === group).map(link => <div key={link.id}>{renderLink(link)}</div>)}
      </div>)}
      {block?.image_url && <img src={block.image_url} alt="" loading="lazy" onError={fallback} />}
    </div>
    <div className="footer-legal" data-rise>
      <span>© {new Date().getFullYear()} {brand}</span>
      {links.filter(link => link.group === 'policy').map(link => <span key={link.id}>{renderLink(link)}</span>)}
    </div>
  </Reveal>;
}
