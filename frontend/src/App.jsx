import {AboutPage,JournalPage,SkinQuiz} from './StorePages';
import {CartBasket,CommunityReviews,EditorialStory,HeroTicker,Newsletter,ProductRail,ReviewForm,StoreFooter,StoreQuestions} from './HomeEditorial';
import {ChatLauncher,Reveal,StoreCallLink,StoreHeader,StoreIcon,supportEmail} from './Storefront';
import React,{useEffect,useLayoutEffect,useRef,useState,createContext,useContext} from 'react';import {Routes,Route,Link,Navigate,useNavigate,useParams,useSearchParams,useLocation} from 'react-router-dom';import {api,errorText} from './services/api';
const C=createContext();const useStore=()=>useContext(C);const money=n=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(n);const slug=s=>s.toLowerCase().replaceAll(' ','-');const fallbackImage='/images/collection.webp';const image=p=>p.image_url||p.image||`/images/${slug(p.category_name||p.name)}.webp`;const fallback=e=>{if(e.currentTarget.getAttribute('src')!==fallbackImage)e.currentTarget.src=fallbackImage};
async function openRazorpayPayment({payment,brand,onSuccess,onFailure,onDismiss}){
 if(!window.Razorpay)await new Promise((resolve,reject)=>{
  const script=document.createElement('script');
  script.src='https://checkout.razorpay.com/v1/checkout.js';
  script.onload=resolve;
  script.onerror=reject;
  document.head.append(script);
 });
 let completed=false;
 const checkout=new window.Razorpay({
  key:payment.key,
  amount:payment.amount,
  currency:'INR',
  order_id:payment.order_id,
  name:brand,
  handler:response=>{completed=true;onSuccess(response)},
  modal:{ondismiss:()=>{if(!completed)onDismiss()}},
 });
 checkout.on('payment.failed',response=>{completed=true;onFailure(response)});
 checkout.open();
}
function useData(path,initial){
 const [result,setResult]=useState(null);
 useEffect(()=>{
  const controller=new AbortController();
  api.get(path,{signal:controller.signal}).then(response=>{
   if(!controller.signal.aborted)setResult({path,data:response.data,error:''});
  }).catch(error=>{
   if(!controller.signal.aborted)setResult({path,data:initial,error:errorText(error)});
  });
  return ()=>controller.abort();
 },[path]);
 return result?.path===path?[result.data,result.error,false]:[initial,'',true];
}
function Cards({products,showAlternate=false,rise=false}){
 return <div className="cards">{products.map(p=><article key={p.id} data-rise={rise?'':undefined}>
  <WishlistButton product={p}/>
  <Link className="product-photo" to={`/product/${p.id}`} aria-label={p.name}>
   <img src={image(p)} alt="" loading="lazy" onError={fallback}/>
   {showAlternate&&p.alternate_image_url&&p.alternate_image_url!==image(p)&&
    <img key={p.alternate_image_url} className="product-alternate" src={p.alternate_image_url} alt="" loading="lazy" onError={event=>{event.currentTarget.hidden=true}}/>}
  </Link>
  <div className="product-copy"><small>{p.category_name}</small><h3><Link to={`/product/${p.id}`}>{p.name}</Link></h3><p>{money(p.price)}</p><Add p={p}/></div>
 </article>)}</div>
}
function WishlistButton({product}){
 const {wishlist,toggleWishlist}=useStore();
 const saved=wishlist.includes(product.id);
 return <button type="button" className="wishlist-button" aria-pressed={saved}
  aria-label={`${saved?'Remove':'Save'} ${product.name} ${saved?'from':'to'} wishlist`}
  onClick={()=>toggleWishlist(product.id)}><StoreIcon name="heart"/></button>;
}
function Wishlist(){
 const {wishlist,products}=useStore();
 const saved=products.filter(product=>wishlist.includes(product.id));
 return <section className="wishlist-page">
  <h1>Your wishlist</h1>
  {saved.length ? <Cards products={saved}/> :
    <><p>Save products you want to come back to using the heart on each product.</p><Link className="button" to="/shop">Browse products</Link></>}
 </section>;
}
function Add({p,label='Add to bag'}){
 const {change,cart}=useStore();
 const count=cart[p.id]||0;
 return <button type="button" className="quick-add" disabled={count>=p.stock} onClick={()=>change(p.id,current=>Math.min(current+1,p.stock))}>
  {!p.stock?'Sold out':count>=p.stock?'Stock limit reached':count?`Add another (${count} in bag)`:label}
 </button>
}
function AmbientParticles(){
 return <div className="ambient-particles" aria-hidden="true">
  {Array.from({length:6},(_,index)=><span key={index} className={index%3===0?'ambient-star':'ambient-bubble'}>
   {index%3===0?'✦':''}
  </span>)}
 </div>
}
function Home(){
 const {site,products,categories,cart,change}=useStore();
 const [basketMessage,setBasketMessage]=useState('');
 const [selected,setSelected]=useState(null);
 const [featuredFilter,setFeaturedFilter]=useState(null);
 const categoriesWithProducts=categories.filter(c=>products.some(product=>product.category===c.id));
 const discoveryCategory=categoriesWithProducts.find(c=>c.id===selected)||categoriesWithProducts[0];
 const discoveryProducts=products.filter(p=>p.category===discoveryCategory?.id).slice(0,3);
 const featured=products.filter(p=>p.featured);
 const filteredCategory=categoriesWithProducts.find(category=>category.id===featuredFilter);
 const favourites=filteredCategory
  ? products.filter(product=>product.category===filteredCategory.id).sort((a,b)=>Number(b.featured)-Number(a.featured))
  : featured;
 const carousel=products.filter(p=>p.carousel_order!=null).sort((a,b)=>a.carousel_order-b.carousel_order||a.id-b.id);
 function addToBasket(id){
  const product=carousel.find(p=>p.id===id);
  if(!product)return;
  const count=cart[id]||0;
  if(count>=product.stock){
   setBasketMessage(product.stock?'Available quantity is already in your cart.':'This product is sold out.');
   return;
  }
  change(id,n=>Math.min(n+1,product.stock));
  setBasketMessage(`${product.name} added (${count+1} in cart).`);
 }
 return <div className="home">
  <section className="hero editorial-hero">
   {(site.image_url||site.banner)&&<img className="campaign-backdrop" src={site.image_url||site.banner} alt="" fetchPriority="high" onError={fallback}/>}
   <div className="hero-copy">
    {site.hero_label&&<small>{site.hero_label}</small>}
    <h1>{site.headline||'Everyday care. Timeless glow.'}</h1>
    {site.subtitle&&<p>{site.subtitle}</p>}
    <Link className="button" to="/shop">{site.hero_button||'Explore collection'}</Link>
   </div>
   <ProductRail products={carousel} cart={cart} onAdd={addToBasket} image={image} fallback={fallback} money={money}
    basket={<CartBasket products={products} cart={cart} onAdd={addToBasket} money={money} message={basketMessage}/>}/>
  </section>
  <HeroTicker text={site.hero_ticker}/>
  {discoveryCategory&&<Reveal className="discovery-section" rise>
   <div className="discovery-guide" data-rise>
    <h2>{site.discovery_heading}</h2><p>{site.discovery_intro}</p>
    <div className="category-filters" aria-label="Choose a product category" role="group">
     {categoriesWithProducts.map((category,index)=><button key={category.id} type="button"
      aria-pressed={discoveryCategory.id===category.id}
      style={{'--ritual-button-delay':`${Math.min(index,7)*55}ms`}}
      onClick={()=>setSelected(category.id)}><span>{category.name}</span></button>)}
    </div>
   </div>
   <div className="discovery-products" data-rise>
    <div className="discovery-label"><h3>{discoveryCategory.name}</h3><Link to={`/shop?category=${discoveryCategory.id}`}>View all</Link></div>
    <div key={discoveryCategory.id} className="featured-results"><Cards products={discoveryProducts} showAlternate/></div>
   </div>
  </Reveal>}
  {categories.length>0&&<Reveal className="home-collections" rise>
   <div className="section-heading" data-rise><h2>{site.category_heading||'Shop by category'}</h2><Link to="/shop">View all products</Link></div>
   <Categories tiles/>
  </Reveal>}
  <EditorialStory block={site.editorial?.story} fallback={fallback}/>
  <CommunityReviews site={site} products={products} image={image} fallback={fallback}/>
  <StoreQuestions site={site}/>
  {featured.length>0&&<Reveal className="featured-section" rise>
   <div className="section-heading" data-rise>
    <h2>{site.featured_heading||'Discover our favourites'}</h2>
    <Link to={filteredCategory?`/shop?category=${filteredCategory.id}`:'/shop'}>View all products</Link>
   </div>
   {categoriesWithProducts.length>1&&<div className="category-filters" data-rise aria-label="Filter favourite products" role="group">
    <button type="button" aria-pressed={!featuredFilter} onClick={()=>setFeaturedFilter(null)}>All</button>
    {categoriesWithProducts.map(category=><button key={category.id} type="button" aria-pressed={featuredFilter===category.id} onClick={()=>setFeaturedFilter(category.id)}>{category.name}</button>)}
   </div>}
   <div className="featured-shelf" data-rise>
    <div key={featuredFilter} className="featured-scroll" role="region" aria-label="Favourite products" tabIndex={0}>
     <Cards products={favourites.slice(0,4)} showAlternate/>
    </div>
   </div>
  </Reveal>}
  <Newsletter block={site.editorial?.newsletter} fallback={fallback}/>
 </div>
}
function Categories({tiles=false}){
 const {categories}=useStore();
 return <div className={`categories${tiles?' collection-tiles':''}`}>{categories.map((c,index)=><Link key={c.id} to={`/shop?category=${c.id}`} data-rise={tiles?'':undefined} style={tiles?undefined:{'--category-delay':`${Math.min(index,7)*75}ms`}}>
  <div className="category-photo"><img src={image(c)} alt="" loading="lazy" onError={fallback}/></div><h3>{c.name}</h3>
 </Link>)}</div>
}
function Shop(){const {site,categories}=useStore();const [params,set]=useSearchParams();const [p,e,loading]=useData('products/?'+params.toString(),[]);function update(k,v){const n=new URLSearchParams(params);v?n.set(k,v):n.delete(k);set(n)}return <section><h1>{site.shop_heading||"The collection"}</h1><div className="filters"><input placeholder="Search products" value={params.get('q')||''} onChange={e=>update('q',e.target.value)}/><select value={params.get('category')||''} onChange={e=>update('category',e.target.value)}><option value="">All categories</option>{categories.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select><select value={params.get('sort')||''} onChange={e=>update('sort',e.target.value)}><option value="">Recommended</option><option value="price">Price low to high</option><option value="-price">Price high to low</option></select></div>{e&&<p role="alert">{e}</p>}{loading?<p role="status">Loading products...</p>:<Reveal key={params.toString()} as="div" className="shop-product-grid" rise><Cards products={p} showAlternate rise/></Reveal>}
{!loading&&!e&&!p.length&&<p>No products to display.</p>}</section>}
function Detail(){const {id}=useParams();const [p,e]=useData(`products/${id}/`,null);const [n,N]=useState(1);const {change,cart}=useStore();const go=useNavigate();if(!p)return <p>{e||'Loading…'}</p>;return <><section className="detail"><figure><WishlistButton product={p}/><img src={image(p)} alt={p.name} onError={fallback}/>{p.illustrative_photo&&<figcaption>Illustrative product photo</figcaption>}</figure><div><small>{p.category_name}</small><h1>{p.name}</h1><h2>{money(p.price)}</h2><p>{p.description}</p><p>{p.stock} available</p><input aria-label="Quantity" type="number" min="1" max={p.stock} value={n} onChange={e=>N(Number(e.target.value))}/><button className="detail-add" disabled={n<1||n+(cart[p.id]||0)>p.stock} onClick={()=>change(p.id,n+(cart[p.id]||0))}>Add to bag</button><button disabled={n<1||n+(cart[p.id]||0)>p.stock} onClick={()=>{change(p.id,n+(cart[p.id]||0));go('/checkout')}}>Buy now</button></div></section><ReviewForm key={p.id} productId={p.id}/></>}
function Cart(){
 const {cart,products,change}=useStore();
 const rows=products.filter(product=>cart[product.id]);
 const total=rows.reduce((sum,product)=>sum+product.price*cart[product.id],0);
 return <section className="cart-page">
  <h1>Your bag</h1>
  {rows.map(product=><div className="line" key={product.id}>
   <img src={image(product)} alt={product.name} loading="lazy" onError={fallback}/>
   <Link to={`/product/${product.id}`}>{product.name}</Link>
   <div className="cart-quantity" role="group" aria-label={`${product.name} quantity`}>
    <button type="button" aria-label={`Reduce ${product.name} quantity`} disabled={cart[product.id]<=1} onClick={()=>change(product.id,current=>Math.max(1,current-1))}>−</button>
    <output aria-live="polite">{cart[product.id]}</output>
    <button type="button" aria-label={`Add one ${product.name}`} disabled={cart[product.id]>=product.stock} onClick={()=>change(product.id,current=>Math.min(product.stock,current+1))}>+</button>
   </div>
   <span>{money(product.price*cart[product.id])}</span>
   <button type="button" onClick={()=>change(product.id,0)}>Remove</button>
  </div>)}
  <h2>Total {money(total)}</h2>
  {rows.length?<Link className="button" to="/checkout">Checkout</Link>:<Link to="/shop">Continue shopping</Link>}
 </section>;
}
function Auth({register=false}){
 const go=useNavigate();
 const {setAuth}=useStore();
 const [err,E]=useState('');
 const [busy,B]=useState(false);
 const [pendingRegistration,setPendingRegistration]=useState(null);
 async function startRegistration(event){
  event.preventDefault();E('');B(true);
  const values=Object.fromEntries(new FormData(event.currentTarget));
  try{
   const {data}=await api.post('register/',values);
   setPendingRegistration(values);
   E(data.message);
  }catch(error){E(errorText(error))}
  finally{B(false)}
 }
 async function verifyRegistration(event){
  event.preventDefault();E('');B(true);
  const code=new FormData(event.currentTarget).get('code');
  try{
   await api.post('register/verify/',{email:pendingRegistration.email,code});
   const {data}=await api.post('login/',{
    username:pendingRegistration.username,
    password:pendingRegistration.password1,
   });
   sessionStorage.setItem('access',data.access);sessionStorage.setItem('refresh',data.refresh);setAuth(true);go('/account');
  }catch(error){E(errorText(error))}
  finally{B(false)}
 }
 async function resendRegistrationCode(){
  E('');B(true);
  try{
   const {data}=await api.post('register/',pendingRegistration);
   E(data.message);
  }catch(error){E(errorText(error))}
  finally{B(false)}
 }
 async function signIn(event){
  event.preventDefault();E('');B(true);
  const values=Object.fromEntries(new FormData(event.currentTarget));
  try{
   const {data}=await api.post('login/',values);
   sessionStorage.setItem('access',data.access);sessionStorage.setItem('refresh',data.refresh);setAuth(true);go('/account');
  }catch(error){E(errorText(error))}
  finally{B(false)}
 }
 return <section className="form">
  <h1>{register?'Create account':'Welcome back'}</h1>
  {register&&pendingRegistration?<>
   <p>Enter the six-digit code sent to {pendingRegistration.email}. The code expires in 10 minutes.</p>
   <form onSubmit={verifyRegistration}>
    <label htmlFor="registration-code">Email verification code</label>
    <input id="registration-code" name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength="6" required/>
    <button disabled={busy}>{busy?'Verifying…':'Verify email and create account'}</button>
   </form>
   <button type="button" className="form-secondary" disabled={busy} onClick={resendRegistrationCode}>Resend code</button>
   <button type="button" className="form-secondary" disabled={busy} onClick={()=>{setPendingRegistration(null);E('')}}>Use a different email</button>
  </>:register?<form onSubmit={startRegistration}>
   <label>Username<input name="username" autoComplete="username" required/></label>
   <label>Email address<input name="email" type="email" autoComplete="email" required/></label>
   <label>Password<input name="password1" type="password" autoComplete="new-password" required/></label>
   <label>Confirm password<input name="password2" type="password" autoComplete="new-password" required/></label>
   <button disabled={busy}>{busy?'Sending code…':'Send verification code'}</button>
  </form>:<form onSubmit={signIn}>
   <label>Username<input name="username" autoComplete="username" required/></label>
   <label>Password<input name="password" type="password" autoComplete="current-password" required/></label>
   <button disabled={busy}>{busy?'Signing in…':'Sign in'}</button>
  </form>}
  <p role={register&&pendingRegistration?'status':'alert'}>{err}</p>
  {!register&&<Link to="/forgot-password">Forgot password?</Link>}
  <p><Link to={register?'/login':'/register'}>{register?'Already registered? Sign in':'Create an account'}</Link></p>
 </section>
}
function PasswordReset(){
 const [email,setEmail]=useState('');
 const [requested,setRequested]=useState(false);
 const [complete,setComplete]=useState(false);
 const [message,setMessage]=useState('');
 const [error,setError]=useState('');
 const [busy,setBusy]=useState(false);
 async function requestCode(event){
  event.preventDefault();setError('');setBusy(true);
  const requestedEmail=new FormData(event.currentTarget).get('email');
  try{
   const {data}=await api.post('password-reset/request/',{email:requestedEmail});
   setEmail(requestedEmail);setMessage(data.message);setRequested(true);
  }catch(reason){setError(errorText(reason))}
  finally{setBusy(false)}
 }
 async function updatePassword(event){
  event.preventDefault();setError('');setBusy(true);
  const values=Object.fromEntries(new FormData(event.currentTarget));
  try{
   const {data}=await api.post('password-reset/verify/',{...values,email});
   setMessage(data.message);setComplete(true);
  }catch(reason){setError(errorText(reason))}
  finally{setBusy(false)}
 }
 return <section className="form">
  <h1>Reset password</h1>
  {complete?<><p role="status">{message}</p><Link to="/login">Return to sign in</Link></>:requested?<>
   <p>{message}</p>
   <form onSubmit={updatePassword}>
    <label htmlFor="reset-code">Email verification code</label>
    <input id="reset-code" name="code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength="6" required/>
    <label>New password<input name="new_password1" type="password" autoComplete="new-password" required/></label>
    <label>Confirm new password<input name="new_password2" type="password" autoComplete="new-password" required/></label>
    <button disabled={busy}>{busy?'Updating…':'Verify code and reset password'}</button>
   </form>
   <button type="button" className="form-secondary" disabled={busy} onClick={()=>{setRequested(false);setMessage('');setError('')}}>Request another code</button>
  </>:<form onSubmit={requestCode}>
   <p>Enter the email address linked to your account. If it exists, we’ll send a reset code.</p>
   <label>Email address<input name="email" type="email" autoComplete="email" defaultValue={email} required/></label>
   <button disabled={busy}>{busy?'Requesting…':'Send reset code'}</button>
  </form>}
  {error&&<p role="alert">{error}</p>}
  {!complete&&<p><Link to="/login">Return to sign in</Link></p>}
 </section>
}
function Checkout(){
 const {cart,products,auth,removeOrderedItems,site}=useStore();
 const [err,E]=useState('');
 const [busy,B]=useState(false);
 const [phone,setPhone]=useState('');
 const [postalCode,setPostalCode]=useState('');
 const [paymentMethod,setPaymentMethod]=useState('razorpay');
 const [pendingOrder,setPendingOrder]=useState(null);
 const go=useNavigate();
 const rows=products.filter(product=>cart[product.id]);
 const itemCount=Object.values(cart).reduce((sum,count)=>sum+count,0);
 const subtotal=rows.reduce((sum,product)=>sum+product.price*cart[product.id],0);
 const cartIsEmpty=itemCount===0;
 const hasUnavailableItems=rows.length!==Object.keys(cart).length;

 async function startPayment(event){
  event.preventDefault();
  B(true);
  E('');
  let pendingPayment=null;
  try{
   const form=new FormData(event.currentTarget);
   const address=[
    form.get('fullName'),
    form.get('phone'),
    form.get('streetAddress'),
    `${form.get('city')}, ${form.get('state')} ${form.get('postalCode')}`,
   ].join('\n');
   const {data:d}=await api.post('checkout/',{address,items:cart,payment_method:paymentMethod});
   pendingPayment=d;
   removeOrderedItems(cart);
   if(paymentMethod==='cod'){
    B(false);
    go(`/orders/${d.order}`);
    return;
   }
   setPendingOrder(d);
   await openRazorpayPayment({
    payment:d,
    brand:site.brand||'Velora Beauty',
    onSuccess:async response=>{
     try{
      const result=await api.post(`payments/${d.id}/verify/`,response);
      go(`/orders/${result.data.order}`);
     }catch(error){
      go(`/orders/${d.order}`,{state:{paymentIssue:`Payment could not be confirmed. Please refresh the order status or contact support. ${errorText(error)}`}});
     }finally{
      B(false);
     }
    },
    onDismiss:async()=>{
     try{
      await api.post(`payments/${d.id}/verify/`,{failed:true});
      go(`/orders/${d.order}`,{state:{paymentMessage:'Payment was cancelled. You can try Razorpay again or switch to cash on delivery.'}});
     }catch(error){
      go(`/orders/${d.order}`,{state:{paymentIssue:`Payment status could not be updated. ${errorText(error)}`}});
     }finally{
      B(false);
     }
    },
    onFailure:async()=>{
     try{
      await api.post(`payments/${d.id}/verify/`,{failed:true});
      go(`/orders/${d.order}`,{state:{paymentMessage:'Payment failed. You can try Razorpay again or switch to cash on delivery.'}});
     }catch(error){
      go(`/orders/${d.order}`,{state:{paymentIssue:`Payment failed and its status could not be recorded. ${errorText(error)}`}});
     }finally{
      B(false);
     }
    },
   });
  }catch(error){
   if(pendingPayment){
    try{
     await api.post(`payments/${pendingPayment.id}/verify/`,{failed:true});
     go(`/orders/${pendingPayment.order}`,{state:{paymentMessage:'The secure payment window could not open. You can retry or switch to cash on delivery.'}});
    }catch(recordError){
     go(`/orders/${pendingPayment.order}`,{state:{paymentIssue:`The payment window could not open and its status could not be recorded. ${errorText(recordError)}`}});
    }
   }else{
    E(errorText(error));
   }
   B(false);
  }
 }

 if(!auth)return <section className="checkout-page">
  <div className="checkout-heading"><p className="checkout-kicker">Secure checkout</p><h1>Sign in to continue</h1></div>
  <div className="checkout-panel checkout-signin"><p>Your bag will be ready when you sign in.</p><Link className="button" to="/login">Sign in</Link></div>
 </section>;

 return <section className="checkout-page">
  <div className="checkout-heading">
   <p className="checkout-kicker">Secure checkout</p>
   <h1>Delivery & payment</h1>
   <p>Enter your delivery details and review your bag before placing your order.</p>
  </div>
  {cartIsEmpty?pendingOrder?<div className="checkout-panel checkout-empty">
   <h2>Order placed — complete payment</h2>
   <p>Finish the payment in the secure Razorpay window. If it was closed, you can review payment options on your order page.</p>
   <Link className="button" to={`/orders/${pendingOrder.order}`}>View order and payment options</Link>
  </div>:<div className="checkout-panel checkout-empty">
   <h2>Your bag is empty</h2>
   <p>Add something you love before continuing to checkout.</p>
   <Link className="button" to="/shop">Explore the collection</Link>
  </div>:<div className="checkout-layout">
   <div className="checkout-panel checkout-form">
    <div className="checkout-panel-heading">
     <span className="checkout-step">01</span>
     <div><h2>Delivery details</h2><p>Where should we send your order?</p></div>
    </div>
    <form onSubmit={startPayment}>
     <label>Full name<input name="fullName" type="text" autoComplete="name" required maxLength={100}/></label>
     <div className="checkout-fields">
      <label>Mobile number<input name="phone" type="tel" autoComplete="tel" inputMode="numeric" pattern="[0-9]{10}" title="Enter exactly 10 digits" required minLength={10} maxLength={10} value={phone} onChange={event=>setPhone(event.target.value.replace(/\D/g,'').slice(0,10))}/></label>
      <label>Pincode<input name="postalCode" type="text" autoComplete="postal-code" inputMode="numeric" pattern="[0-9]{6}" title="Enter exactly 6 digits" required minLength={6} maxLength={6} value={postalCode} onChange={event=>setPostalCode(event.target.value.replace(/\D/g,'').slice(0,6))}/></label>
      <label className="checkout-field-wide">Street address<textarea name="streetAddress" autoComplete="street-address" required minLength={8} maxLength={500}/></label>
      <label>City<input name="city" type="text" autoComplete="address-level2" required maxLength={100}/></label>
      <label>State / region<input name="state" type="text" autoComplete="address-level1" required maxLength={100}/></label>
     </div>
     <fieldset className="checkout-payment-options">
      <legend>Payment method</legend>
      <label className={`checkout-payment-option${paymentMethod==='razorpay'?' is-selected':''}`}>
       <input type="radio" name="payment_method" value="razorpay" checked={paymentMethod==='razorpay'} onChange={()=>setPaymentMethod('razorpay')}/>
       <span><strong>Pay online with Razorpay</strong><small>UPI, cards, net banking and more</small></span>
      </label>
      <label className={`checkout-payment-option${paymentMethod==='cod'?' is-selected':''}`}>
       <input type="radio" name="payment_method" value="cod" checked={paymentMethod==='cod'} onChange={()=>setPaymentMethod('cod')}/>
       <span><strong>Cash on delivery</strong><small>Pay when your order arrives</small></span>
      </label>
     </fieldset>
     <p className="checkout-secure-note">{paymentMethod==='razorpay'?'Your payment is processed securely by Razorpay. Card details are never stored by Velora.':'Pay the delivery partner in cash when your order arrives.'}</p>
     <button className="checkout-submit" disabled={busy||hasUnavailableItems}>
      {busy?'Preparing your order…':paymentMethod==='cod'?`Place COD order · ${money(subtotal)}`:`Pay ${money(subtotal)} securely`}
     </button>
     {hasUnavailableItems&&<p role="alert">Some items in your bag are unavailable. <Link to="/cart">Review your bag</Link> before checkout.</p>}
     {err&&<p className="checkout-error" role="alert">{err}</p>}
    </form>
   </div>
   <aside className="checkout-panel checkout-summary" aria-labelledby="checkout-summary-title">
    <div className="checkout-panel-heading">
     <span className="checkout-step">02</span>
     <div><h2 id="checkout-summary-title">Your order</h2><p>{itemCount} {itemCount===1?'item':'items'} in your bag</p></div>
    </div>
    <ul className="checkout-items">
     {rows.map(product=><li className="checkout-item" key={product.id}>
      <img src={image(product)} alt="" onError={fallback}/>
      <div className="checkout-item-copy"><strong>{product.name}</strong><span>Qty {cart[product.id]}</span></div>
      <span className="checkout-item-price">{money(product.price*cart[product.id])}</span>
     </li>)}
    </ul>
    <div className="checkout-totals">
     <div><span>Subtotal</span><span>{money(subtotal)}</span></div>
     <div><span>Delivery</span><span>Free</span></div>
     <div className="checkout-total"><strong>Total</strong><strong>{money(subtotal)}</strong></div>
    </div>
    <Link className="checkout-edit" to="/cart">Edit bag</Link>
   </aside>
  </div>}
 </section>;
}
function Account(){
 const [account,error,loading]=useData('account/',null);
 const {signOut}=useStore();
 const navigate=useNavigate();
 return <section className="account-page">
  <div className="account-heading">
   <div><p className="account-kicker">YOUR VELORA ACCOUNT</p><h1>My account</h1>{account&&<p>{account.username} · {account.email}</p>}</div>
   <button type="button" onClick={()=>{signOut();navigate('/login')}}>Sign out</button>
  </div>
  {loading&&<p role="status">Loading your account...</p>}
  {error&&<p className="tracking-error" role="alert">{error} <Link to="/login">Sign in again</Link></p>}
  {account&&<div id="orders" className="account-orders">
   <div className="account-orders-heading"><div><p className="account-kicker">YOUR PURCHASES</p><h2>My orders</h2></div><span>{account.orders.length} {account.orders.length===1?'order':'orders'}</span></div>
   {account.orders.length?<div className="account-order-list">
    {account.orders.map(order=>{
     const deliveryStatus=order.paid||order.payment_method==='cod'?order.status:order.payment_state==='Failed'?'Payment failed':'Payment pending';
     const paymentLabel=order.paid?'Paid':order.payment_method==='cod'?'Cash on delivery':order.payment_state==='Failed'?'Payment failed':'Razorpay';
     return <article className="account-order-card" key={order.id}>
      <div className="account-order-reference"><span>ORDER</span><strong>VEL-{order.id}</strong><time>{new Date(order.created).toLocaleDateString()}</time></div>
      <div className="account-order-info">
       <span className={`account-order-status${order.payment_state==='Failed'&&!order.paid?' is-failed':''}`}>{deliveryStatus}</span>
       <small>{paymentLabel}</small>
       <strong>{money(order.total)}</strong>
      </div>
      <p className="account-order-items">{order.items.map(item=>`${item.name} × ${item.quantity}`).join(' · ')}</p>
      <Link className="button account-track-button" to={`/orders/${order.id}`}>{order.payment_state==='Failed'&&!order.paid?'View order & resolve payment':'View order & track'}</Link>
     </article>;
    })}
   </div>:<div className="account-empty-orders"><p>You haven’t placed an order yet.</p><Link className="button" to="/shop">Explore the collection</Link></div>}
  </div>}
 </section>;
}
function DeliveryVanIcon(){
 return <svg aria-hidden="true" viewBox="0 0 64 40" fill="none">
  <path d="M4 8h34v23H4zM38 16h12l10 10v5H38z" stroke="currentColor" strokeWidth="3" strokeLinejoin="round"/>
  <path d="M44 19v7h11l-7-7z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round"/>
  <circle cx="16" cy="32" r="5" fill="currentColor"/>
  <circle cx="49" cy="32" r="5" fill="currentColor"/>
 </svg>;
}
function Tracking(){
 const {id}=useParams();
 const {site,clear}=useStore();
 const location=useLocation();
 const [refresh,setRefresh]=useState(0);
 const [paymentBusy,setPaymentBusy]=useState(false);
 const [actionError,setActionError]=useState(location.state?.paymentIssue||'');
 const [actionMessage,setActionMessage]=useState(location.state?.paymentMessage||'');
 const [tracking,setTracking]=useState(null);
 const order=tracking?.id===id?tracking.order:null;
 const error=tracking?.id===id?tracking.error:'';
 const loading=tracking?.id!==id||tracking.refresh!==refresh;
 useEffect(()=>{
  const controller=new AbortController();
  let timer;
  async function update(){
   try{
    const {data}=await api.get(`orders/${id}/`,{signal:controller.signal});
    if(!controller.signal.aborted)setTracking({id,refresh,order:data,error:''});
   }catch(failure){
    const canKeepOrder=![401,403,404].includes(failure.response?.status);
    if(!controller.signal.aborted)setTracking(previous=>({
     id,refresh,
     order:previous?.id===id&&canKeepOrder?previous.order:null,
     error:errorText(failure),
    }));
   }
   if(!controller.signal.aborted)schedule();
  }
  function schedule(){
   timer=window.setTimeout(()=>{if(document.hidden)schedule();else update();},30000);
  }
  update();
  return ()=>{controller.abort();window.clearTimeout(timer);};
 },[id,refresh]);
 const stages=['Order Placed','Processing','Shipped','Out for Delivery','Delivered'];
 const currentStage=order?stages.indexOf(order.status):-1;
 const orderConfirmed=order?.paid||order?.payment_method==='cod';
 const progress=orderConfirmed?Math.max(currentStage,0)*20:0;
 const canRecoverPayment=order&&!order.paid&&order.payment_method==='razorpay'&&order.payment_state==='Failed';
 const paymentStatus=order?.paid?'Payment confirmed':order?.payment_method==='cod'?'Cash on delivery':order?.payment_state==='Failed'?'Payment failed':'Payment pending';

 async function choosePaymentMethod(paymentMethod){
  setPaymentBusy(true);
  setActionError('');
  setActionMessage('');
  try{
   const {data:payment}=await api.post(`orders/${id}/retry-payment/`,{payment_method:paymentMethod});
   if(paymentMethod==='cod'){
    setActionMessage('Your order is now set to cash on delivery. Pay when it arrives.');
    setPaymentBusy(false);
    setRefresh(value=>value+1);
    return;
   }
   await openRazorpayPayment({
    payment,
    brand:site.brand||'Velora Beauty',
    onSuccess:async response=>{
     try{
      await api.post(`payments/${payment.id}/verify/`,response);
      clear();
      setActionMessage('Payment confirmed. Your order is being updated.');
      setRefresh(value=>value+1);
     }catch(failure){
      setActionError(`Payment could not be confirmed. Please refresh the order status or contact support. ${errorText(failure)}`);
     }finally{
      setPaymentBusy(false);
     }
    },
    onFailure:async()=>{
     try{
      await api.post(`payments/${payment.id}/verify/`,{failed:true});
      setActionError('Payment failed. You can try Razorpay again or switch to cash on delivery.');
      setRefresh(value=>value+1);
     }catch(failure){
      setActionError(`Payment failed and its status could not be recorded. ${errorText(failure)}`);
     }finally{
      setPaymentBusy(false);
     }
    },
    onDismiss:async()=>{
     try{
      await api.post(`payments/${payment.id}/verify/`,{failed:true});
      setActionMessage('Payment cancelled. You can try Razorpay again or switch to cash on delivery.');
      setRefresh(value=>value+1);
     }catch(failure){
      setActionError(`Payment status could not be updated. ${errorText(failure)}`);
     }finally{
      setPaymentBusy(false);
     }
    },
   });
  }catch(failure){
   setActionError(errorText(failure));
   setPaymentBusy(false);
  }
 }

 return <section className="tracking-page">
  <div className="tracking-heading">
   <div><p className="tracking-kicker">ORDER TRACKING</p><h1>Track your order</h1><p>Order VEL-{id}</p></div>
   <div className="tracking-heading-actions"><Link className="tracking-orders-link" to="/account">My orders</Link><button type="button" className="tracking-refresh" onClick={()=>setRefresh(value=>value+1)} disabled={loading}>Refresh status</button></div>
  </div>
  {error&&<p className="tracking-error" role="alert">{error}</p>}
  {loading&&!order&&<p role="status">Loading your order...</p>}
  {order&&<>
   <div className="tracking-overview">
    <div className="tracking-current-status" aria-live="polite">
     <span className="tracking-status-icon"><DeliveryVanIcon/></span>
     <div><p>Current status</p><h2>{orderConfirmed?order.status:paymentStatus}</h2><span>{orderConfirmed?'We’ll keep you updated as your order moves.':'Your order will be prepared after payment is confirmed.'}</span></div>
    </div>
    <div className="tracking-order-total"><span>ORDER TOTAL</span><strong>{money(order.total)}</strong><small>{order.payment_method==='cod'?'Cash on delivery':'Razorpay'}</small></div>
   </div>
   {canRecoverPayment&&<div className="tracking-payment-recovery">
    <div><p className="tracking-kicker">PAYMENT NEEDED</p><h2>Payment wasn’t completed</h2><p>No payment has been confirmed for this order. Retry online or switch to cash on delivery.</p></div>
    <div className="tracking-payment-actions">
     <button type="button" disabled={paymentBusy} onClick={()=>choosePaymentMethod('razorpay')}>{paymentBusy?'Opening secure payment…':'Retry with Razorpay'}</button>
     <button type="button" className="tracking-cod-button" disabled={paymentBusy} onClick={()=>choosePaymentMethod('cod')}>Switch to cash on delivery</button>
    </div>
   </div>}
   {actionError&&<p className="tracking-error" role="alert">{actionError}</p>}
   {actionMessage&&<p className="tracking-message" role="status">{actionMessage}</p>}
   <div className="tracking-panel">
    <div className="tracking-panel-heading"><div><p className="tracking-kicker">DELIVERY JOURNEY</p><h2>Order progress</h2></div><span className={`tracking-payment-badge${order.paid?' is-paid':''}`}>{paymentStatus}</span></div>
    <div className="tracking-road" aria-hidden="true" style={{'--tracking-progress':`${progress}%`}}>
     <span className="tracking-road-fill"/>
     <span className={`tracking-van-marker${orderConfirmed?'':' is-waiting'}`}><DeliveryVanIcon/></span>
    </div>
    <ol className="tracking-steps" aria-label="Order progress">
     {stages.map((status,index)=>{
      const completed=orderConfirmed&&index<=currentStage;
      return <li key={status} className={`tracking-step${completed?' is-complete':''}${orderConfirmed&&index===currentStage?' is-current':''}`} aria-current={orderConfirmed&&index===currentStage?'step':undefined}>
       <span className="tracking-step-marker">{completed?'✓':index+1}</span><span>{status}</span>
      </li>;
     })}
    </ol>
   </div>
   <div className="tracking-details-grid">
    <div className="tracking-panel">
     <h2>Items in this order</h2>
     <ul className="tracking-items">{order.items.map((item,index)=><li key={`${item.name}-${index}`}><span>{item.name} <small>× {item.quantity}</small></span><strong>{money(item.price*item.quantity)}</strong></li>)}</ul>
    </div>
    {order.history?.length>0&&<div className="tracking-panel">
     <h2>Status history</h2>
     <ol className="tracking-history">{order.history.map((event,index)=><li key={`${event.status}-${event.created}-${index}`}><strong>{event.status}</strong><time>{new Date(event.created).toLocaleString()}</time></li>)}</ol>
    </div>}
   </div>
  </>}
 </section>;
}
function Contact(){
 const {site}=useStore();
 const [message,setMessage]=useState(null);
 const [mailRequested,setMailRequested]=useState(false);
 const [pending,setPending]=useState(false);
 const location=useLocation();
 const emailHeading=useRef(null);
 const email=supportEmail(site.email);
 useEffect(()=>{
  if(location.hash==='#email-support')emailHeading.current?.focus();
 },[location.hash,location.key]);

 async function submit(event){
  event.preventDefault();
  const form=event.currentTarget;
  setPending(true);
  setMessage(null);
  try{
   await api.post('contact/',Object.fromEntries(new FormData(form)));
   setMessage({text:'Message sent to Velora. Thank you for getting in touch.',kind:'success'});
   form.reset();
  }catch(error){setMessage({text:errorText(error),kind:'error'})}
  finally{setPending(false)}
 }

 return <section className="contact-page">
  <div className="contact-details">
   <h1>Contact us</h1>
   {site.contact_address&&<address>{site.contact_address}</address>}
   <StoreCallLink phone={site.contact_phone} className="button contact-call"/>
  </div>
  <div className="contact-message">
   <h2 id="email-support" ref={emailHeading} tabIndex={-1}>Email Velora</h2>
   {email&&<p><a className="contact-email" href={`mailto:${email}`} onClick={()=>setMailRequested(true)}>Open mail app <span>({email})</span></a></p>}
   <p className="contact-feedback" role="status">
    {mailRequested&&'Send your draft from your mail app. If no app opens, use the form below.'}
   </p>
   <p>You can also send a message directly using this form.</p>
   <form onSubmit={submit}>
    <label>Name<input name="name" autoComplete="name" required maxLength={100}/></label>
    <label>Email address<input name="email" type="email" autoComplete="email" required maxLength={254}/></label>
    <label>Message<textarea name="message" rows="4" required/></label>
    <button disabled={pending}>{pending?'Sending...':'Send message'}</button>
   </form>
   <p className="contact-feedback" data-kind={message?.kind} role="status">{message?.text}</p>
  </div>
 </section>;
}
function ChatProducts({content,onOpenProduct}){
 const {products}=useStore();
 const normalize=text=>text.toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
 const reply=` ${normalize(content)} `;
 const matches=products.filter(product=>{
  const name=normalize(product.name);
  return name&&reply.includes(` ${name} `);
 }).slice(0,3);
 if(!matches.length)return null;
 return <ul className="chat-products" aria-label="Products from the Velora catalog">
  {matches.map(product=><li key={product.id}>
   <Link to={`/product/${product.id}`} onClick={onOpenProduct}>
    <img src={image(product)} alt="" loading="lazy" onError={fallback}/>
    <span><strong>{product.name}</strong><span>{money(product.price)}</span></span>
   </Link>
   <Add p={product} label="Add to cart"/>
  </li>)}
 </ul>;
}
function LiveChat({onClose}){
 const location=useLocation();
 const navigate=useNavigate();
 const [conversationId,setConversationId]=useState(()=>localStorage.getItem('velora-chat-conversation')||'');
 const [messages,setMessages]=useState([]);
 const [status,setStatus]=useState('Connecting…');
 const [error,setError]=useState('');
 const [sending,setSending]=useState(false);
 const [draft,setDraft]=useState('');
 const messagesRef=useRef(null);
 const sendAttemptRef=useRef(0);
 const widgetRef=useRef(null);
 useEffect(()=>{
  const list=messagesRef.current;
  if(list)list.scrollTop=list.scrollHeight;
 },[messages,sending]);
 useEffect(()=>{
  function closeOnOutsideClick(event){
   if(widgetRef.current&&!widgetRef.current.contains(event.target))onClose();
  }
  document.addEventListener('pointerdown',closeOnOutsideClick);
  return ()=>document.removeEventListener('pointerdown',closeOnOutsideClick);
 },[onClose]);
 useEffect(()=>{
  if(!conversationId)return;
  let active=true;
  const base=new URL(api.defaults.baseURL);
  const socketUrl=new URL(`/ws/chat/${conversationId}/`,base);
  socketUrl.protocol=socketUrl.protocol==='https:'?'wss:':'ws:';
  const socket=new WebSocket(socketUrl);
  setStatus('Connecting…');
  socket.addEventListener('open',()=>{if(active)setStatus('Connected')});
  socket.addEventListener('close',()=>{if(active)setStatus('Disconnected. Reload the page to reconnect.')});
  socket.addEventListener('error',()=>{if(active)setStatus('Live connection failed. Check that the chat server is running.')});
  socket.addEventListener('message',event=>{
   const incoming=JSON.parse(event.data);
   if(active){
    setMessages(current=>current.some(message=>message.id===incoming.id)?current:[...current,incoming]);
    if(incoming.sender==='assistant')setError('');
   }
  });
  api.get(`chat/${conversationId}/messages/`).then(({data})=>{
   if(active)setMessages(current=>[...data,...current.filter(message=>!data.some(item=>item.id===message.id))]);
  }).catch(reason=>{
   if(active){setError(errorText(reason));if(reason.response?.status===404){localStorage.removeItem('velora-chat-conversation');setConversationId('')}}
  });
  return ()=>{active=false;socket.close()};
 },[conversationId]);
 async function sendMessageContent(rawContent){
  const content=rawContent.trim();
  if(!content||sending)return;
  const attempt=++sendAttemptRef.current;
  setError('');
  setSending(true);
  let activeConversationId=conversationId;
  try{
   if(!activeConversationId){
    const {data}=await api.post('chat/',{});
    activeConversationId=data.id;
    localStorage.setItem('velora-chat-conversation',activeConversationId);
    setConversationId(activeConversationId);
   }
   const {data}=await api.post(`chat/${activeConversationId}/messages/`,{content});
   setMessages(current=>[...current,...data.messages.filter(message=>!current.some(existing=>existing.id===message.id))]);
   if(attempt===sendAttemptRef.current){setDraft('');setError('')}
  }catch(reason){
   let detail=errorText(reason);
   if(activeConversationId){
    try{
     const {data}=await api.get(`chat/${activeConversationId}/messages/`);
     setMessages(current=>[...data,...current.filter(message=>!data.some(item=>item.id===message.id))]);
     if(data.some(message=>message.sender==='customer'&&message.content===content))setDraft('');
    }catch(refreshError){detail+=` (History refresh failed: ${errorText(refreshError)})`}
   }
   if(attempt===sendAttemptRef.current)setError(detail);
  }
  finally{setSending(false)}
 }
 function sendMessage(event){
  event.preventDefault();
  sendMessageContent(draft);
 }
 function newConversation(){localStorage.removeItem('velora-chat-conversation');setConversationId('');setMessages([]);setError('')}
 return <aside ref={widgetRef} className="live-chat-widget" role="dialog" aria-label="Velora Beauty chat assistant">
  <div className="chat-window">
   <header className="chat-window-header">
    <div className="chat-avatar"><StoreIcon name="botanicalChat"/></div>
    <div className="chat-heading">
     <p className="chat-eyebrow">VELORA BEAUTY</p>
     <h1>Beauty assistant</h1>
     <p>Skincare, makeup, haircare, and more.</p>
    </div>
    <div className="chat-header-actions">
     {conversationId&&<button type="button" className="chat-new" onClick={newConversation}>New chat</button>}
     <button type="button" className="chat-close" onClick={onClose} aria-label="Close chat">×</button>
    </div>
   </header>
   <div className="chat-content">
    {error&&<p role="alert" className="chat-error">{error}</p>}
    {conversationId&&<p className="chat-sr-only" role="status">{status}</p>}
    <ol ref={messagesRef} className="chat-messages" aria-label="Chat messages" aria-live="polite">
     {!messages.length&&<li className="chat-message chat-assistant">
      <strong>Velora beauty assistant</strong>
      <p>Hi! I’m Velora’s beauty assistant. Ask me about skincare, makeup, or haircare.</p>
     </li>}
     {messages.map(message=><li key={message.id} className={`chat-message chat-${message.sender}`}>
      <strong>{message.sender==='staff'?'Velora team':message.sender==='assistant'?'Velora beauty assistant':'You'}</strong>
      <p>{message.content}</p>
      {message.sender==='assistant'&&<ChatProducts content={message.content} onOpenProduct={event=>{
       if(event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
       onClose();
       if(location.pathname==='/chat'){
        event.preventDefault();
        navigate(event.currentTarget.getAttribute('href'),{replace:true});
       }
      }}/>}
      <time dateTime={message.created}>{new Date(message.created).toLocaleTimeString()}</time>
     </li>)}
    </ol>
    {!messages.length&&!sending&&<div className="chat-suggestions">
     <button type="button" onClick={()=>sendMessageContent('Show me your products')}>Browse products</button>
     <button type="button" onClick={()=>sendMessageContent('Suggest a moisturizer')}>Find a moisturizer</button>
    </div>}
    {sending&&<p className="chat-typing" role="status" aria-live="polite">Velora is typing…</p>}
    <form className="chat-compose" onSubmit={sendMessage}>
     <label className="chat-sr-only" htmlFor="chat-content">Your beauty question</label>
     <div className="chat-compose-row">
      <textarea id="chat-content" name="content" rows="1" maxLength="1000" placeholder="Type a beauty question…" value={draft} onChange={event=>setDraft(event.target.value)} onKeyDown={event=>{if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();sendMessageContent(draft)}}} disabled={sending} required/>
      <button className="chat-send" aria-label="Send message" disabled={sending||!draft.trim()}>
       <svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M4 12h15m-6-6 6 6-6 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg>
      </button>
     </div>
    </form>
   </div>
  </div>
 </aside>
}
function Info({page,title}){
 const {site}=useStore();
 const parts=site[page]?.trim().split(/\r?\n\s*\r?\n/)||[];
 return <section className="policy-page" aria-labelledby="policy-title">
  <div className="policy-card">
   <h1 id="policy-title">{title}</h1>
   {parts.map((part,index)=>{
    if(!part.startsWith('## '))return <p key={index}>{part}</p>;
    const [heading,...body]=part.split(/\r?\n/);
    return <div className="policy-part" key={index}>
     <h2>{heading.slice(3)}</h2>
     {body.length>0&&<p>{body.join('\n')}</p>}
    </div>;
   })}
   <Link className="policy-contact" to="/contact">Contact support</Link>
  </div>
 </section>;
}

export default function App(){
 const [site,se]=useData('site/',{});
 const [products,pe]=useData('products/',[]);
 const [categories,ce]=useData('categories/',[]);
 const location=useLocation();
 const navigate=useNavigate();
 const [chatOpen,setChatOpen]=useState(false);
 const [auth,setAuth]=useState(!!sessionStorage.getItem('access'));
 const [cart,setCart]=useState(()=>{
  try{return JSON.parse(localStorage.getItem('velora-cart')||'{}')}catch{return {}}
 });
 const cartRef=useRef(cart);
 const [wishlist,setWishlist]=useState(()=>{
  try{
   const saved=JSON.parse(localStorage.getItem('velora-wishlist')||'[]');
   return Array.isArray(saved)?saved.filter(Number.isInteger):[];
  }catch{return []}
 });
 useLayoutEffect(()=>{
  window.scrollTo({top:0,behavior:'instant'});
 },[location.pathname]);
 useEffect(()=>{
  const handleExpiredSession=()=>setAuth(false);
  window.addEventListener('velora:auth-expired',handleExpiredSession);
  return ()=>window.removeEventListener('velora:auth-expired',handleExpiredSession);
 },[]);
 useEffect(()=>{
  const syncCart=event=>{
   if(event.key!=='velora-cart')return;
   try{
    const next=event.newValue?JSON.parse(event.newValue):{};
    const normalized=next&&typeof next==='object'&&!Array.isArray(next)?next:{};
    cartRef.current=normalized;
    setCart(normalized);
   }catch{
    cartRef.current={};
    setCart({});
   }
  };
  window.addEventListener('storage',syncCart);
  return ()=>window.removeEventListener('storage',syncCart);
 },[]);
 useEffect(()=>{if(site.brand)document.title=site.brand},[site.brand]);
 useEffect(()=>{localStorage.setItem('velora-wishlist',JSON.stringify(wishlist))},[wishlist]);

 function toggleWishlist(id){
  setWishlist(current=>current.includes(id)?current.filter(productId=>productId!==id):[...current,id]);
 }

 function persistCart(next){
  localStorage.setItem('velora-cart',JSON.stringify(next));
  cartRef.current=next;
  setCart(next);
 }
 function change(id,quantity){
  const current=cartRef.current;
  const next={...current};
  const count=typeof quantity==='function'?quantity(current[id]||0):quantity;
  if(count>0)next[id]=count;
  else delete next[id];
  persistCart(next);
 }
 function removeOrderedItems(items){
  const next={...cartRef.current};
  Object.entries(items).forEach(([id,quantity])=>{
   const remaining=(next[id]||0)-quantity;
   if(remaining>0)next[id]=remaining;
   else delete next[id];
  });
  persistCart(next);
 }
 function clear(){
  persistCart({});
 }
 function signOut(){sessionStorage.removeItem('access');sessionStorage.removeItem('refresh');setAuth(false)}
 const bagCount=Object.values(cart).reduce((sum,count)=>sum+count,0);
 const wishlistCount=products.filter(product=>wishlist.includes(product.id)).length;
 const showingChat=chatOpen||location.pathname==='/chat';
 const routeLocation=location.pathname==='/chat'?{...location,pathname:'/'}:location;
 function closeChat(){
  setChatOpen(false);
  if(location.pathname==='/chat')navigate('/',{replace:true});
 }
 return <C.Provider value={{site,products,categories,cart,change,clear,removeOrderedItems,wishlist,toggleWishlist,auth,setAuth,signOut}}>
  <AmbientParticles/>
  <StoreHeader brand={site.brand||'Velora Beauty'} auth={auth} bagCount={bagCount} wishlistCount={wishlistCount}/>
  <main id="store-main" className={location.pathname==='/skin-quiz'?'quiz-main':undefined}>
   {(se||pe||ce)&&<p role="alert">Backend unavailable: {se||pe||ce}</p>}
   <div className="route-view" key={routeLocation.pathname}>
    <Routes location={routeLocation}>
     <Route path="/" element={<Home/>}/>
     <Route path="/shop" element={<Shop/>}/>
     <Route path="/categories" element={<section className="categories-page"><h1>Categories</h1><Categories/></section>}/>
     <Route path="/product/:id" element={<Detail/>}/>
     <Route path="/cart" element={<Cart/>}/>
     <Route path="/wishlist" element={<Wishlist/>}/>
     <Route path="/checkout" element={<Checkout/>}/>
     <Route path="/login" element={<Auth/>}/>
     <Route path="/register" element={<Auth register/>}/>
     <Route path="/forgot-password" element={<PasswordReset/>}/>
     <Route path="/account" element={auth?<Account/>:<Navigate to="/login" replace/>}/>
     <Route path="/orders/:id" element={<Tracking/>}/>
     <Route path="/contact" element={<Contact/>}/>
     <Route path="/about" element={<AboutPage site={site} fallback={fallback}/>}/>
     <Route path="/blog" element={<JournalPage site={site} fallback={fallback}/>}/>
     <Route path="/skin-quiz" element={<SkinQuiz products={products} renderProducts={items=><Cards products={items}/>}/>}/>
     <Route path="/privacy" element={<Info page="privacy" title="Privacy policy"/>}/>
     <Route path="/terms" element={<Info page="terms" title="Terms & conditions"/>}/>
     <Route path="*" element={<section><h1>Page not found</h1><Link to="/">Return home</Link></section>}/>
    </Routes>
   </div>
  </main>
  <StoreFooter site={site} fallback={fallback}/>
  {showingChat
   ? <LiveChat onClose={closeChat}/>
   : <ChatLauncher onClick={()=>setChatOpen(true)}/>}
 </C.Provider>
}
