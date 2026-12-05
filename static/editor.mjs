const find = (id) => document.getElementById(id);
const status = find('status');
const pages = [];
for (let i = 0; i <= 4; i++) {
  const section = document.createElement('section');
  section.className = 'page';
  const heading = document.createElement('h3');
  heading.textContent = i ? `${i} ページ` : 'ひょうし';
  const img = document.createElement('img');
  img.alt = `${heading.textContent}の 絵`;
  img.hidden = true;
  const button = document.createElement('button');
  button.textContent = '絵を つくる';
  button.setAttribute('aria-label', `${heading.textContent}の 絵を つくる`);
  let entry = null;
  const label = document.createElement('label');
  if (i) {
    label.textContent = 'おはなし';
    entry = document.createElement('textarea');
    entry.maxLength = 180;
    label.append(entry);
  }
  const page = {entry, img, encoded: null};
  button.addEventListener('click', () => task('絵を つくっています…', async () => {
    const response = await post('/api/illustration', {page:i, text: i ? entry.value : find('title').value});
    page.encoded = (await response.json()).png;
    img.src = `data:image/png;base64,${page.encoded}`;
    img.hidden = false;
    return `${heading.textContent}の 絵が できました。`;
  }));
  section.append(heading, img);
  if (i) section.append(label);
  section.append(button);
  find('pages').append(section);
  pages.push(page);
}

async function post(path, data) {
  const response = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
  if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error ?? 'リクエストに しっぱいしました。');
  return response;
}
async function task(message, work) {
  const controls = [...document.querySelectorAll('button')];
  controls.forEach(control => {control.disabled = true;});
  status.textContent = message;
  try { status.textContent = await work(); }
  catch (error) { status.textContent = error.message; }
  finally { controls.forEach(control => {control.disabled = false;}); }
}
find('draft').addEventListener('click', () => task('下書きを つくっています…', async () => {
  const data = await (await post('/api/story', {title:find('title').value, hero:find('hero').value, idea:find('idea').value})).json();
  find('title').value = data.title;
  pages.forEach((page,index) => {
    if (page.entry) page.entry.value = data.pages[index-1];
    page.img.hidden = true;
    page.img.removeAttribute('src');
    page.encoded = null;
  });
  return '４ページの 下書きが できました。';
}));
find('pdf').addEventListener('click', () => task('PDF を つくっています…', async () => {
  const response = await post('/api/pdf', {title:find('title').value, pages:pages.slice(1).map(page => page.entry.value),
    images:pages.map(page => page.encoded), orientation:find('orientation').value});
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement('a');
  link.href = url;
  link.download = 'picture-book.pdf';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 15000);
  return 'PDF を ダウンロードしました。';
}));
