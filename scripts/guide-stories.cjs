"use strict";

// Language-specific editorial decisions. Measurements always come from the archived CSVs.
module.exports = {
  "zh-CN": {
    name: "简体中文", headline: ["第一次领先，", "能保持多久？"],
    intro: "2013 年，<i>电脑</i>在这组中文图书中首次超过<i>计算机</i>。四年后，<i>计算机</i>重新领先。2020 年，次序又翻转了一次。",
    example: "第一次换位", period: [2012, 2013], focus: [2010, 2022], selected: 2013,
    scope: "仅比较这两个词形。曲线连接两年的排名，圆点和菱形标出年度观测。",
    labels: ["导航", "选择语言", "跳到正文", "图表", "引用", "探索年度数据", "查看复现步骤", "暂停动画", "继续播放", "各年领先词形", "每百万份额", "数据与方法", "词频与排名", "中文图书", "年度数据", "原始查询", "静态图", "阅读指南", "复制", "已复制", "查看源码"],
  },
  fr: {
    name: "Français", headline: ["Deux graphies.", "Un seul croisement."],
    intro: "De 1965 à 1966, <i>clé</i> et <i>clef</i> gagnent toutes deux en fréquence. La hausse de <i>clé</i> est plus forte. Elle passe en tête et y reste jusqu’en 2022.",
    example: "Le changement de rang", period: [1965,1966], focus: [1960,1971], selected: 1966,
    scope: "Seules ces deux graphies sont classées. Les lignes relient les observations annuelles.",
    labels: ["Navigation", "Choisir la langue", "Aller au contenu", "Graphiques", "Citer", "Explorer les données", "Refaire le calcul", "Pause", "Reprendre", "Graphie en tête", "par million", "Données et méthode", "Fréquence et rang", "Livres en français", "Données annuelles", "Requêtes", "Figure statique", "Guide de lecture", "Copier", "Copié", "Code source"],
  },
  de: {
    name: "Deutsch", headline: ["Gleicher Rang.", "Größerer Abstand."],
    intro: "<i>Straße</i> liegt von 1900 bis 2022 jedes Jahr vor <i>Strasse</i>. Der Vorsprung beträgt zu Beginn rund 21 pro Million und am Ende rund 90.",
    example: "Häufigkeit pro Million", period: [1900,2022], focus: [1944,1954], selected: 1949, max: 100,
    scope: "Die Linien verbinden nur die beiden Randjahre. Die vollständige Zeitreihe zeigt auch die Spitze von 1949.",
    labels: ["Navigation", "Sprache wählen", "Zum Inhalt", "Grafiken", "Zitieren", "Jahreswerte erkunden", "Berechnung prüfen", "Pause", "Fortsetzen", "Häufigere Form", "pro Million", "Daten und Methode", "Häufigkeit und Rang", "Deutschsprachige Bücher", "Jahreswerte", "Abfragen", "Statische Grafik", "Lesehilfe", "Kopieren", "Kopiert", "Quellcode"],
  },
  es: {
    name: "Español", headline: ["¿Con tilde", "o sin ella?"],
    intro: "En 2012, <i>sólo</i> era más frecuente que <i>solo</i> en estos libros. Un año después se invirtió el orden. ¿Qué usos se mezclan al contar las dos grafías?",
    example: "Un cambio de posición", period: [2012,2013], focus: [2007,2018], selected: 2013,
    scope: "Se comparan dos grafías. Las líneas unen los rangos observados en cada año.",
    labels: ["Navegación", "Elegir idioma", "Ir al contenido", "Gráficos", "Citar", "Explorar los datos", "Repetir el cálculo", "Pausa", "Reanudar", "Grafía más frecuente", "por millón", "Datos y método", "Frecuencia y rango", "Libros en español", "Datos anuales", "Consultas", "Gráfico estático", "Guía de lectura", "Copiar", "Copiado", "Código fuente"],
  },
  it: {
    name: "Italiano", headline: ["Due parole.", "Un sorpasso."],
    intro: "Nel 1979 <i>computer</i> supera <i>calcolatore</i> nei libri in italiano. La frequenza di <i>calcolatore</i> cambia di pochissimo. Quanto cresce quella di <i>computer</i>?",
    example: "Il sorpasso del 1979", period: [1978,1979], focus: [1974,1985], selected: 1979,
    scope: "La classifica comprende solo le due forme. Le linee collegano le osservazioni annuali.",
    labels: ["Navigazione", "Scegli la lingua", "Vai al contenuto", "Grafici", "Citazione", "Esplora i dati", "Ripeti il calcolo", "Pausa", "Riprendi", "Forma più frequente", "per milione", "Dati e metodo", "Frequenza e posizione", "Libri in italiano", "Dati annuali", "Richieste", "Grafico statico", "Guida alla lettura", "Copia", "Copiato", "Codice sorgente"],
  },
  ru: {
    name: "Русский", headline: ["Две формы.", "Смена лидера."],
    intro: "В 2000 году в русскоязычных книгах слово <i>компьютер</i> обошло по частоте аббревиатуру <i>ЭВМ</i>. Как изменились частоты обеих форм?",
    example: "Когда сменился лидер", period: [1999,2000], focus: [1994,2005], selected: 2000,
    scope: "Сравниваются только две формы. Линии соединяют их позиции в двух соседних годах.",
    labels: ["Навигация", "Выбрать язык", "К содержанию", "Графики", "Цитирование", "Данные по годам", "Повторить расчёт", "Пауза", "Продолжить", "Лидер по годам", "на миллион", "Данные и метод", "Частота и ранг", "Книги на русском языке", "Годовые данные", "Запросы", "Статичный график", "Как читать график", "Копировать", "Скопировано", "Исходный код"],
  },
  he: {
    name: "עברית", headline: ["שני כתיבים.", "אותו סדר."],
    intro: "בכל שנה מ־1970 עד 2022 היה הכתיב <i>טלוויזיה</i> שכיח יותר מהכתיב <i>טלויזיה</i> בספרים בעברית. כיצד השתנה הפער ביניהם?",
    example: "שכיחות למיליון", period: [1970,2022], focus: [2011,2022], selected: 2022, max: 8,
    scope: "הקווים מחברים רק את השנה הראשונה והאחרונה. את כל השנים אפשר לבדוק בתרשים למטה.",
    labels: ["ניווט", "בחירת שפה", "דילוג לתוכן", "תרשימים", "ציטוט", "עיון בנתונים השנתיים", "שחזור החישוב", "השהיה", "המשך", "הכתיב השכיח בכל שנה", "למיליון", "נתונים ושיטה", "שכיחות ודירוג", "ספרים בעברית", "נתונים שנתיים", "שאילתות", "תרשים סטטי", "מדריך לקריאה", "העתקה", "הועתק", "קוד המקור"],
  },
};
