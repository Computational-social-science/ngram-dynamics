const keys = [
  'label', 'compare', 'frequency', 'rank', 'window', 'focus', 'full', 'fraction',
  'annual', 'year', 'reading', 'form', 'note', 'play', 'pause', 'previous', 'next',
  'changes', 'comparisons', 'hint', 'fallback', 'error', 'first', 'same', 'change',
  'gap', 'unranked'
];

const localized = {
  en: ['Interactive annual comparison', 'Compare', 'Frequency', 'Rank', 'Period', 'Focus', 'Full period', 'Viewer share × 10⁶', 'Annual · No smoothing', 'Selected year', 'Annual reading', 'Form', 'Ranks use unrounded query fractions.', 'Play', 'Pause', 'Previous switch', 'Next switch', 'Leader changes', 'Comparable year pairs', 'Drag the slider or select a point on the chart. The arrows jump between changes of leader.', 'The static chart and annual CSV are available on this page.', 'The interactive data could not be loaded. Use the static chart and CSV.', 'First year in this period.', 'Leader unchanged', 'New leader', 'The adjacent years cannot be compared.', 'No strict rank for this year.'],
  'zh-CN': ['年度互动比较', '对比', '频率', '排名', '时间范围', '局部', '全期', 'Viewer 份额 × 10⁶', '逐年 · 无平滑', '所选年份', '年度读数', '词形', '排名按查询返回的未舍入份额计算。', '播放', '暂停', '上一次首位更替', '下一次首位更替', '首位更替次数', '可比较年对', '拖动滑块或点按图表选择年份。箭头可跳到相邻的首位更替。', '本页提供静态图和年度 CSV。', '无法加载交互数据。请查看静态图和 CSV。', '这是所选时段的第一年。', '首位不变', '新的首位', '相邻年份无法比较。', '本年无法确定严格排名。'],
  fr: ['Comparaison annuelle interactive', 'Comparer', 'Fréquence', 'Rang', 'Période', 'Extrait', 'Période entière', 'Part du Viewer × 10⁶', 'Par an · Sans lissage', 'Année sélectionnée', 'Valeurs annuelles', 'Graphie', 'Le rang repose sur les fractions non arrondies.', 'Lire', 'Pause', 'Changement précédent', 'Changement suivant', 'Changements en tête', 'Paires d’années comparables', 'Déplacez le curseur ou touchez le graphique. Les flèches passent au changement de tête suivant ou précédent.', 'Le graphique statique et le CSV annuel figurent sur cette page.', 'Données interactives indisponibles. Consultez le graphique statique et le CSV.', 'Première année de cette période.', 'Même graphie en tête', 'Nouvelle graphie en tête', 'Ces deux années consécutives sont incomparables.', 'Aucun rang strict pour cette année.'],
  de: ['Interaktiver Jahresvergleich', 'Vergleich', 'Häufigkeit', 'Rang', 'Zeitraum', 'Ausschnitt', 'Gesamtzeitraum', 'Viewer-Anteil × 10⁶', 'Jährlich · Ungeglättet', 'Ausgewähltes Jahr', 'Jahreswerte', 'Form', 'Die Rangfolge beruht auf ungerundeten Anteilen.', 'Start', 'Pause', 'Voriger Führungswechsel', 'Nächster Führungswechsel', 'Führungswechsel', 'Vergleichbare Jahrespaare', 'Jahr per Regler oder im Diagramm wählen. Die Pfeile springen zum vorigen oder nächsten Führungswechsel.', 'Die statische Grafik und die Jahresdaten stehen auf dieser Seite.', 'Interaktive Daten sind nicht verfügbar. Verwenden Sie die statische Grafik und die CSV-Datei.', 'Erstes Jahr im gewählten Zeitraum.', 'Führung unverändert', 'Neue führende Form', 'Diese aufeinanderfolgenden Jahre sind nicht vergleichbar.', 'Für dieses Jahr gibt es keine eindeutige Rangfolge.'],
  es: ['Comparación anual interactiva', 'Comparar', 'Frecuencia', 'Puesto', 'Periodo', 'Detalle', 'Periodo completo', 'Fracción del Viewer × 10⁶', 'Anual · Sin suavizado', 'Año seleccionado', 'Valores anuales', 'Forma', 'Los puestos se calculan con las fracciones sin redondear.', 'Reproducir', 'Pausar', 'Cambio anterior', 'Cambio siguiente', 'Cambios de líder', 'Pares de años comparables', 'Mueve el control o selecciona un punto. Las flechas saltan al cambio de líder anterior o siguiente.', 'El gráfico estático y el CSV anual están en esta página.', 'No se cargaron los datos interactivos. Consulta el gráfico estático y el CSV.', 'Primer año del periodo.', 'Se mantiene la forma más frecuente', 'Nueva forma más frecuente', 'Los años consecutivos no se pueden comparar.', 'Sin clasificación estricta en este año.'],
  it: ['Confronto interattivo per anno', 'Confronto', 'Frequenza', 'Posizione', 'Periodo', 'Dettaglio', 'Intero periodo', 'Quota del Viewer × 10⁶', 'Annuale · Senza smussamento', 'Anno selezionato', 'Valori annuali', 'Forma', 'La posizione dipende dalle quote non arrotondate.', 'Riproduci', 'Pausa', 'Cambio precedente', 'Cambio successivo', 'Cambi al primo posto', 'Coppie di anni confrontabili', 'Sposta il cursore o seleziona un punto sul grafico. Le frecce passano da un cambio al primo posto all’altro.', 'Il grafico statico e il CSV annuale sono in questa pagina.', 'Impossibile caricare i dati interattivi. Consulta il grafico statico e il CSV.', 'Primo anno del periodo.', 'Stessa forma al primo posto', 'Nuova forma al primo posto', 'I due anni consecutivi non sono confrontabili.', 'Per questo anno manca un ordine univoco.'],
  ru: ['Интерактивное сравнение по годам', 'Сравнение', 'Частота', 'Место', 'Период', 'Фрагмент', 'Весь период', 'Доля Viewer × 10⁶', 'По годам · Без сглаживания', 'Выбранный год', 'Данные за год', 'Форма', 'Места определяются по долям без округления.', 'Пуск', 'Пауза', 'Предыдущая смена лидера', 'Следующая смена лидера', 'Смены лидера', 'Сопоставимые пары лет', 'Переместите ползунок или выберите точку на графике. Стрелки ведут к соседним сменам лидера.', 'На странице есть статический график и годовые данные CSV.', 'Интерактивные данные недоступны. См. статический график и CSV.', 'Первый год выбранного периода.', 'Лидер не изменился', 'Новый лидер', 'Соседние годы нельзя сравнить.', 'За этот год строгий порядок не определён.'],
  he: ['השוואה שנתית אינטראקטיבית', 'השוואה', 'שכיחות', 'דירוג', 'תקופה', 'חלון נבחר', 'כל התקופה', 'שיעור ב־Viewer × 10⁶', 'שנתי · ללא החלקה', 'השנה שנבחרה', 'נתונים לשנה', 'צורה', 'הדירוג מבוסס על השיעורים לפני עיגול.', 'הפעלה', 'השהיה', 'החילוף הקודם', 'החילוף הבא', 'חילופים בראש הדירוג', 'זוגות שנים שאפשר להשוות', 'גררו את המחוון או בחרו נקודה בגרף. החצים עוברים בין חילופים בראש הדירוג.', 'התרשים הסטטי וקובץ ה־CSV השנתי מופיעים בדף זה.', 'הנתונים האינטראקטיביים לא נטענו. אפשר לעיין בתרשים הסטטי ובקובץ ה־CSV.', 'השנה הראשונה בתקופה שנבחרה.', 'הצורה המובילה לא השתנתה', 'הצורה המובילה התחלפה', 'אי אפשר להשוות בין שתי השנים הסמוכות.', 'אין דירוג חד־משמעי לשנה זו.']
};

function escape(text) {
  return String(text).replace(/[&<>"]/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[char]);
}

module.exports = function explorer(model) {
  const { lang, corpus, terms, rows, focus, selected } = model;
  const strings = localized[lang];
  if (!strings || !Array.isArray(terms) || terms.length !== 2 || !rows?.length || focus?.length !== 2) {
    throw new TypeError('Expected a localized explorer model with two forms and a focus period');
  }
  const labels = Object.fromEntries(keys.map((key, index) => [key, strings[index]]));
  const text = Object.fromEntries(keys.map(key => [key, escape(labels[key])]));
  const year = escape(selected);
  const fullRange = [rows[0].year, rows.at(-1).year].map(escape).join('–');
  const focusRange = focus.map(escape).join('–');
  const json = JSON.stringify({ ...model, labels }).replace(/[<>&]/g, char => '\\u' + char.charCodeAt(0).toString(16).padStart(4, '0'));
  const button = (value, label, active) => `<button type="button" data-mode="${value}" aria-pressed="${active}">${label}</button>`;
  const windowButton = (value, label, range, active) => `<button type="button" data-window="${value}" aria-pressed="${active}">${label} <bdi dir="ltr">${range}</bdi></button>`;
  const legend = terms.map((term, index) => `<li><i class="symbol s${index}" aria-hidden="true"></i><bdi>‘${escape(term)}’</bdi></li>`).join('');
  return `<section id="explore" class="guide-explorer" lang="${escape(lang)}" dir="${lang === 'he' ? 'rtl' : 'ltr'}" data-view="both" aria-label="${text.label}">
  <noscript><p class="guide-fallback">${text.fallback}</p></noscript>
  <p class="guide-fallback" id="guide-error" role="status" hidden>${text.error}</p>
  <div id="guide-interactive" hidden>
    <div class="toolbar">
      <div class="segment" role="group" aria-label="${text.label}">
        ${button('both', text.compare, true)}${button('frequency', text.frequency, false)}${button('rank', text.rank, false)}
      </div>
      <div class="windows" role="group" aria-label="${text.window}">
        ${windowButton('focus', text.focus, focusRange, true)}${windowButton('full', text.full, fullRange, false)}
      </div>
    </div>
    <div class="visual">
      <div class="plotArea">
        <div id="rawPanel">
          <div class="chartTop"><span class="axis" id="guide-fraction">${text.fraction}</span><span>${text.annual} · <bdi>${escape(corpus)}</bdi></span></div>
          <svg id="rawPlot" dir="ltr" role="img" aria-labelledby="guide-fraction" aria-describedby="legend"></svg>
        </div>
        <div id="rankPanel">
          <div class="chartTop"><span id="axis">${text.rank}</span></div>
          <svg id="plot" dir="ltr" role="img" aria-labelledby="axis" aria-describedby="legend"></svg>
        </div>
        <ul id="legend">${legend}</ul>
        <div class="runner" dir="ltr">
          <button id="play" type="button">${text.play}</button>
          <label class="sr" for="year">${text.year}</label>
          <input id="year" aria-describedby="guide-hint" type="range" min="${escape(focus[0])}" max="${escape(focus[1])}" value="${year}" step="1">
          <button id="previous" type="button" aria-label="${text.previous}" title="${text.previous}">←</button>
          <button id="next" type="button" aria-label="${text.next}" title="${text.next}">→</button>
        </div>
        <small class="hint" id="guide-hint">${text.hint}</small>
      </div>
      <aside aria-label="${text.reading}">
        <div class="yearHead"><output id="picked" for="year">${year}</output></div>
        <table>
          <thead><tr><th scope="col">${text.rank}</th><th scope="col">${text.form}</th><th scope="col">${text.fraction}</th></tr></thead>
          <tbody id="order"></tbody>
        </table>
        <p id="movement" aria-live="polite" aria-atomic="true"></p>
        <small>${text.note}</small>
      </aside>
    </div>
    <div class="readout">
      <dl><div><dt>${text.changes}</dt><dd id="changes">—</dd></div>
          <div><dt>${text.comparisons}</dt><dd id="comparisons">—</dd></div></dl>
    </div>
  </div>
  <script type="application/json" id="guide-explorer-model">${json}</script>
</section>`;
};
