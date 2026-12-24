"use strict";
/* Singapore's school terms and holidays, to fill in on Relief settings' School calendar. The dates are kept here, a year at a time, and are
   never fetched: a new year is added when MOE gives it out (about July of the year before). Pure functions (tests/sgcalendar.test.js).
   2027: MOE, "School Terms and Holidays for 2027", 14 Jul 2026, https://www.moe.gov.sg/news/press-releases/20260714-school-terms-and-holidays-for-2027
         MOM, "Public Holidays for 2027", 18 Jun 2026, https://www.mom.gov.sg/newsroom/press-releases/2026/0618-public-holidays-for-2027
   The vacations need no rows: a date outside the terms is not a school day. */
var SgCalendar = (function () {
  /* terms: [first day, last day]; holidays: [name, first day, last day, "primary" when only primary schools have it] */
  const YEARS = {
    2027: {
      terms: [["2027-01-04", "2027-03-12"], ["2027-03-22", "2027-05-28"], ["2027-06-28", "2027-09-03"], ["2027-09-13", "2027-11-19"]],
      venue_end: "29 Oct 2027",   /* a school used for the SEC written examinations: its last term ends on this day */
      holidays: [["New Year's Day", "2027-01-01", "2027-01-01"], ["Chinese New Year", "2027-02-06", "2027-02-08"], ["Day off in lieu (Chinese New Year)", "2027-02-09", "2027-02-09"],
        ["Hari Raya Puasa", "2027-03-10", "2027-03-10"], ["Good Friday", "2027-03-26", "2027-03-26"], ["Labour Day", "2027-05-01", "2027-05-01"],
        ["Day off in lieu (Labour Day)", "2027-05-03", "2027-05-03"], ["Hari Raya Haji", "2027-05-17", "2027-05-17"], ["Vesak Day", "2027-05-20", "2027-05-20"],
        ["Youth Day holiday", "2027-07-05", "2027-07-05"], ["National Day", "2027-08-09", "2027-08-09"], ["Day after National Day", "2027-08-10", "2027-08-10"],
        ["Teachers' Day", "2027-09-03", "2027-09-03"], ["Children's Day", "2027-10-08", "2027-10-08", "primary"], ["Deepavali", "2027-10-28", "2027-10-28"],
        ["Christmas Day", "2027-12-25", "2027-12-25"], ["Day off in lieu (Christmas Day)", "2027-12-27", "2027-12-27"]]
    }
  };

  const years = today => today ? Object.keys(YEARS).map(Number).filter(y => `${y}-12-31` >= today) : [];

  /* cal's rows as they are, then the year's: a term that shares a day with one there, and a holiday whose days are all in one there, are left out.
     Whether a term starts as an Odd or an Even week is the school's own, so it is left to be chosen */
  function fill(cal, year, primary) {
    const Y = YEARS[year], end = x => x.end || x.start;
    const terms = Y.terms.map(([start, stop], i) => ({ name: `Term ${i + 1}`, start, end: stop, starts_as: null, open: false, id: null }))
      .filter(n => !cal.terms.some(t => t.start && t.start <= n.end && end(t) >= n.start));
    const holidays = Y.holidays.filter(h => primary || h[3] !== "primary").map(([name, start, stop]) => ({ name, start, end: stop }))
      .filter(n => !cal.holidays.some(h => h.start && h.start <= n.start && end(h) >= n.end));
    return { terms: cal.terms.concat(terms), holidays: cal.holidays.concat(holidays), addedTerms: terms.length, addedHolidays: holidays.length };
  }

  return { YEARS, years, fill };
})();
