import assert from 'node:assert/strict';
import {calculateBonus, DEFAULT_TAX, formatMoneyKop} from '../calculator.mjs';
let count=0;const check=(label,fn)=>{fn();count++;};
const points=[
 ['0',0,0],['94.99',0,0],['94.9999999999999999999999999',0,0],
 ['95',95,3],['95.99',95,3],['96',96,6],['96.9999999999999999999',96,6],
 ['97',97,9],['97.99',97,9],['98',98,12],['99',98,12],['99.9999999999999999999',98,12],['100',100,15],['100,00',100,15]
];
const exactExpected=(salaryKop,taxBasis,taxFactor,r1,r2)=>{
 // Independent positive-integer round half up via quotient + remainder.
 const round=(n,d)=>(n/d)+((n%d)*2n>=d?1n:0n);
 const gross=round(salaryKop*BigInt(r1+r2),100n);
 const tax=round(gross*taxBasis,taxFactor*100n);
 return [Number(gross),Number(tax),Number(gross-tax),r1+r2];
};
const money=s=>(BigInt(s.split('.')[0])*100n)+BigInt((s.split('.')[1]??'').padEnd(2,'0'));
const taxRatio=s=>[BigInt(s.replace('.','')),10n**BigInt((s.split('.')[1]??'').length)];
const salaries=['0.01','0.05','0.17','1.01','9999.99','10000.00','38600','999999999.99','1000000000.00'];
const taxes=['0','0.01','12.3456','23','23.5','99.9999999999999999','100'];
for(const salary of salaries){
 for(const tax of taxes){
  for(const [otc,t1,r1] of points){for(const [iw,t2,r2] of points){
   check('matrix',()=>{
    const r=calculateBonus({salary,tax,otc,iw});
    assert.equal(r.status,'ready',JSON.stringify({salary,tax,otc,iw}));
    assert.deepEqual([r.lines.otc.tier,r.lines.otc.rate,r.lines.iw.tier,r.lines.iw.rate],[t1,r1,t2,r2]);
    const {grossKop,taxKop,netKop,rate,grossOTCKop,grossIWKop}=r.totals;
    assert.deepEqual([grossKop,taxKop,netKop,rate],exactExpected(money(salary),...taxRatio(tax),r1,r2));
    assert.equal(grossOTCKop+grossIWKop,grossKop);
    assert.equal(grossKop-taxKop,netKop);
    assert.ok([grossKop,taxKop,netKop].every(Number.isSafeInteger));
   })
  }}
 }
}
const base={salary:'10000',tax:DEFAULT_TAX,otc:'98',iw:'100'};
assert.equal(DEFAULT_TAX,'23');
const invalids=['-1','+1','100.01','100.00000000000000000001','101','569','1000','1%','1e2','0x12','12.','12,','-0','−3','98abc','1 00','2\n3','1  00','100,20.30','9'.repeat(129),true,123,{},[]];
for(const v of invalids){
 for(const field of ['otc','iw','tax']){
   check('invalid',()=>{
    let r=calculateBonus({...base,[field]:v});
    assert.equal(r.status,'invalid',JSON.stringify({field,v}));
    assert.equal(r.totals,null);
    if(field!=='tax')assert.equal(r.lines[field],null);
   })
 }
}
for(const field of Object.keys(base)){
 for(const v of ['',null,undefined,' \u00a0\u202f ']){
   check('empty',()=>{
    const r=calculateBonus({...base,[field]:v});
    assert.equal(r.status,'incomplete');
    assert.equal(r.totals,null);
   })
 }
}
for(const raw of ['0','0.00','-1','1000000000.01','1000000001','1.001','1,000','9999999999999999']){
 check('salary invalid',()=>{let r=calculateBonus({...base,salary:raw});assert.equal(r.status,'invalid');assert.equal(r.totals,null)});
}
for(const salary of ['10 000,00','10\u00a0000,00',' 10\u202f000.00 '])check('locale',()=>assert.equal(calculateBonus({...base,salary}).totals.netKop,207900));
console.log(count,'independent mathematical cases PASS');
