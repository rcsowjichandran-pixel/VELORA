import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Reveal } from './Storefront';

export function AboutPage({ site, fallback }) {
  const about = site.editorial?.about;
  const story = site.editorial?.story;
  const portrait = about?.image_url || story?.image_url;
  return (
    <div className="about-page">
      <section className="about-intro">
        <div><h1>About {site.brand || 'Velora Beauty'}</h1><p>{about?.heading}</p></div>
        {portrait && <img src={portrait} alt="" onError={fallback} />}
      </section>
      {(story || site.about) && <Reveal className="about-story">
        {story && <><h2>{story.heading}</h2><p>{story.body}</p></>}
        {site.about && <p>{site.about}</p>}
      </Reveal>}
      {about?.body && <Reveal className="about-points" aria-label="Our approach">
        {about.body.split(/\n\s*\n/).filter(Boolean).map((paragraph, index) => {
          const [heading, ...body] = paragraph.trim().split('\n');
          return <article key={index}>{body.length
            ? <><h2>{heading}</h2><p>{body.join('\n')}</p></>
            : <p>{heading}</p>}</article>;
        })}
      </Reveal>}
      <section className="about-actions">
        <Link className="button" to="/shop">Explore the collection</Link>
        <Link to="/contact">Get in touch</Link>
      </section>
    </div>
  );
}

export function JournalPage({ site, fallback }) {
  const journal = site.editorial?.journal;
  return <section className="journal-page">
    <h1>The Velora blog</h1>
    {journal && <article>
      {journal.image_url && <img src={journal.image_url} alt="" onError={fallback} />}
      <h2>{journal.heading}</h2><p>{journal.body}</p>
      <Link className="button" to="/categories">Browse by category</Link>
    </article>}
  </section>;
}

const quizQuestions = [
  {
    title: 'How does your skin usually feel by midday?',
    options: [
      { label: 'Dry or tight', match: /hydrat|cream/i },
      { label: 'Shiny across my face', match: /gel|cleanser/i },
      { label: 'Shiny around my nose and forehead', match: /gel|toner/i },
      { label: 'Often feels sensitive', match: /gentle|cream cleanser/i },
    ],
  },
  {
    title: 'What would you like to focus on?',
    options: [
      { label: 'More moisture', match: /hydrat|moisturiz|cream/i },
      { label: 'A simple cleansing step', match: /cleanser|toner/i },
      { label: 'Adding a serum', match: /serum/i },
      { label: 'A lightweight finish', match: /light|gel|toner/i },
    ],
  },
];

export function SkinQuiz({ products, renderProducts }) {
  const [answers, setAnswers] = useState([]);
  const heading = useRef(null);
  const changed = useRef(false);
  const step = answers.length;
  const question = quizQuestions[step];

  useEffect(() => {
    if (changed.current) heading.current?.focus({ preventScroll: true });
  }, [step]);

  function updateAnswers(next) {
    changed.current = true;
    setAnswers(next);
  }

  function score(product) {
    const label = `${product.name} ${product.category_name}`;
    return Number(answers[1].match.test(label)) * 4 + Number(answers[0].match.test(product.name)) * 2 + Number(product.featured);
  }

  const recommendations = question ? [] : products
    .filter(product => product.stock > 0 && answers.some(answer => answer.match.test(`${product.name} ${product.category_name}`)))
    .sort((a, b) => score(b) - score(a))
    .slice(0, 3);

  return <section className="skin-quiz">
    <div className="quiz-shell" data-finished={!question}>
      <div className="quiz-intro">
        <div><p>Skin quiz</p><h1>Find a routine that suits you</h1></div>
        <p>Two quick choices to help you explore Velora’s face-care essentials.</p>
        <div className="quiz-progress" role="progressbar" aria-label="Quiz progress" aria-valuemin={0} aria-valuemax={2} aria-valuenow={step}>
          {[0, 1, 2].map(index => <span key={index} className={index <= step ? 'reached' : undefined} />)}
        </div>
      </div>
      <div className="quiz-panel" key={step}>
        <p className="quiz-step">{question ? `Question ${step + 1} of ${quizQuestions.length}` : 'Your results'}</p>
        <h2 tabIndex={-1} ref={heading}>{question ? question.title : 'A few products to explore'}</h2>
        {question ? <div className="quiz-options">
          {question.options.map(option => <button key={option.label} type="button" onClick={() => updateAnswers([...answers, option])}>
            {option.label}
          </button>)}
        </div> : <div className="quiz-results">
          {recommendations.length ? renderProducts(recommendations) : <p>Explore the full catalog for more options.</p>}
          <Link to="/shop">Browse all products</Link>
        </div>}
        {step > 0 && <div className="quiz-actions">
          <button type="button" onClick={() => updateAnswers(answers.slice(0, -1))}>Back</button>
          {!question && <button type="button" onClick={() => updateAnswers([])}>Start over</button>}
        </div>}
      </div>
    </div>
  </section>;
}
