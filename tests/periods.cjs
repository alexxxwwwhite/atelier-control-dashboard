const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const text=fs.readFileSync('site/real.js','utf8');
const bootstrap=text.slice(text.indexOf('const CURRENT_PERIOD='),text.indexOf('const rProduct='));
const periodFn=text.slice(text.indexOf('function rPeriod()'),text.indexOf('function rMonthlyValue'));
function setup(period,last,old){
 const controls={period:{value:'month'},dateFrom:{},dateTo:{}};
 const c={LIVE:{period,asOf:last,financial:[{period},{period:old}],units:[]},LAST:last,$:id=>controls[id],dateLabel:s=>s,shift:(s,n)=>new Date(Date.parse(s)+n*86400000).toISOString().slice(0,10),customRange:[],range(){},applyDates(){},render(){},controls};
 vm.createContext(c);vm.runInContext(bootstrap+periodFn,c);return c;
}
let c=setup('2026-12','2026-12-02','2026-11');assert.equal(c.rPeriod(),'2026-12');assert.equal(c.range()[0],'2026-12-01');
c.controls.period.value='m:2026-11';assert.equal(c.rPeriod(),'2026-11');assert.equal(c.range()[1],'2026-11-30');
c.controls.period.value='week';assert.equal(c.rPeriod(),null);assert.equal(c.range()[0],'2026-11-26');
c=setup('2027-01','2027-01-02','2026-12');assert.equal(c.rPeriod(),'2027-01');c.controls.period.value='m:2026-12';assert.equal(c.range()[1],'2026-12-31');
c=setup('2028-03','2028-03-02','2028-02');c.controls.period.value='m:2028-02';assert.equal(c.range()[1],'2028-02-29');
console.log('Periods: December, January rollover, archived November, rolling days and leap year passed');
