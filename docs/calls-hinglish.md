# Phone calls: electrician and Jain (Hinglish)

Read these out or forward them on WhatsApp. Ask for photos wherever it
says so; they settle most questions without a visit.

## 1. Electrician: 7.5 HP motor ka starter check karna hai

"Bhaiya, farm pe jo 7.5 HP submersible ka starter panel laga hai, uska
thoda detail chahiye. Main February mein aa raha hoon, us se pehle samajhna
hai ki automation ke liye kya kya lagega. Panel khol ke, bijli band karke,
yeh sab check karke photo WhatsApp pe bhej do."

**Photos chahiye**
1. Poore panel ka photo, dhakkan khol ke, saaf roshni mein.
2. Contactor ka close-up, jis pe company aur model number likha ho.
3. Overload relay (OLR) ka close-up, jis pe ampere ki setting dikhe.
4. Contactor ki coil pe jo voltage likha hai (220/230 V ya 415 V), uska
   close-up.
5. Agar panel ke andar wiring diagram chipka hai, to uska photo.

**Sawaal**
1. Starter kaunsa hai: DOL (seedha chalu) ya star-delta? Ya koi auto
   panel / mobile starter?
2. Contactor ki coil kitne volt ki hai: 230 V (ek phase aur neutral) ya
   415 V (do phase ke beech)?
3. Panel mein **single phasing preventer (SPP)** ya **phase failure
   relay** laga hai kya? Agar hai, to uski company aur model, aur kya usme
   koi **extra contact** khali hai (NO/NC)?
4. Contactor pe koi **extra aux contact** khali hai kya? Nahi hai to
   upar se **add-on aux block** lag sakta hai kya?
5. OLR pe bhi koi khali contact hai kya (trip hone pe signal dene wala)?
6. Panel pe **neutral** aata hai kya? (Humara Zigbee switch 230 V pe
   chalega, neutral chahiye.)
7. Panel pe **auto/manual switch** pehle se hai kya? Start-Stop button aur
   volt meter, ampere meter hain kya?
8. Motor chalte waqt ampere meter kitna dikhata hai? Teeno phase ka
   voltage kitna aata hai?
9. Earthing ka pit hai kya? Panel ki body earth se judi hai kya?
10. Motor ki cable kitne mm ki hai, aur MCB/main switch kitne ampere ka
    hai?
11. Panel ke andar extra jagah kitni hai? Ek chhota relay aur ek DIN rail
    switch lagane ki jagah hai kya?

**2 HP pump ke liye bhi**
12. 2 HP motor ek phase ki hai ya teen phase ki?
13. Uska starter kaisa hai, aur coil kitne volt ki hai? Photo bhej do.

**Ghar ke liye**
14. Inverter kaun si company aur model ka hai, kitne VA ka? Usme **UPS
    mode** ka option hai kya?
15. February tak ghar ki wiring itni ho jayegi ki switch boxes mein smart
    switch lag sakein?

"Yeh sab pata chal jaye to main yahan se sahi saaman le ke aaunga. Aapke
din bhi February ke liye book karne hain, approx 5-6 din ka kaam hoga."

## 2. Jain Irrigation manager: plumbing aur bill

"Namaste ji. Drip ka jo 6 acre ka kaam hai, uske baare mein kuch baatein
pakki karni hain. Bijli ka saara kaam (solenoid ki wiring, controller,
panel) hum khud apne electrician se karwayenge. Aapse sirf plumbing ka
kaam chahiye: kuch saaman hum denge, aapke plumber ko fit karna hai."

**Hum kya denge, aap fit karoge**
1. **6 solenoid valve** (har zone ka ek) aur **1 chhota solenoid**
   venturi ki suction line pe. "Inko manifold pe fit karna hai, bina
   wiring ke."
   - Aapke manifold ke hisaab se **valve ka size** kya rakhein: 2 inch ya
     2.5 inch?
   - Thread kaunsa chahiye (BSP chudi?) ya flange? **Union** laga dena
     taaki valve bina pipe kaate nikal sake.
   - Har zone pe solenoid ke saath ek **manual ball valve** bhi chahiye.
2. **Water meter** (2 inch, pulse wala): filter ke **baad** main line pe.
   Uske liye seedhi pipe ki jagah chhodni hai (meter ke aage-peeche).
3. **2 pressure sensor**: filter se pehle ek, filter ke baad ek. Dono jagah
   **G1/4 (quarter inch) ka tapping point** chahiye, har ek pe chhota
   ball valve.

**Design pakka karna hai**
0. Zone ka naksha bhej raha hoon (`land-layout.svg`): 2.40 hectare mein **6
   barabar zone**, har ek 0.393 hectare. Beech mein 4 m ki seedhi sadak
   hai, jo peeche notch tak jaati hai; wahan tractor ghumane ke liye
   8 × 8 m ki jagah hai. Zone 2 se 6 seedhe rectangle hain (lagbhag
   97 × 41 m). **Zone 1 sadak ke dono
   taraf do patti** hai (har ek 97 × 20 m), dono ek hi valve pe, submain
   sadak ke neeche se jaayegi. Lateral beech ke submain se dono taraf
   lagbhag 48 m. Isi hisaab se design aur bill banana.
4. Aapke engineer ne kaha tha 2-3 zone ek saath chal sakte hain. Woh
   **dripper kitne LPH** ka maan ke bola tha? (1 LPH, 1.6 ya 2 LPH?)
5. Hum **ek saath 3 zone tak** chalana chahte hain. To **hydrocyclone,
   disc filter, meter aur manifold** us flow ke hisaab se rakhna (approx
   35 m³/h). Bill mein 50 m³/h ke 2 hydrocyclone hain, woh zyada bade
   hain; ek sahi size ka aur ek disc filter.
6. **Zone 6 karne hain, 9 nahi.** To 6 zone valve aur 6 flush valve, aur
   75 mm ki pipe bhi kam lagegi.
7. Motor ke baad **NRV (non-return valve)** dono motor pe, aur **pressure
   relief valve**: kitne pe set karoge? (PVC pipe 4 kg ki hai, to us se
   neeche.)
8. Venturi ki suction line pe **NRV aur ball valve**, aur venturi **filter
   se pehle** lagana.
9. **Air release valve** har zone ki submain pe ek (bill mein sirf ek
   ₹40 wala hai).
10. Manifold pe **4 khali stub (cap laga ke)**: baaki zameen abhi tenant ke
    paas hai, baad mein drip mein aa sakti hai.
11. Filter ke aage **1 metre jagah** chahiye, filter saaf karne ke liye.

**Bill**
12. Revised bill kab tak bhejoge, sab badlav ke saath?
13. Bill mein "Total (A+B+C+D)" aur "Total cost with GST" mein ₹2,798 ka
    farak hai, woh kya hai?
14. Hamare diye hue solenoid aur meter lagne se aapki **warranty** pe koi
    farak padega kya?

**Khudai aur time**
15. Trench kab khodoge? Usi trench mein hum **bijli aur internet ke
    conduit** daalenge. Main ek sheet bhej raha hoon (kaunsa pipe kahan,
    kitna gehra). Bharne se pehle har trench ka **photo** bhej dena.
16. Head unit ka kaam kab tak hoga? Hamare solenoid aur meter farm pe kab
    tak pahunchne chahiye?
17. Jab main February mein aaunga, ek din aapka plumber/engineer saath ho
    to sab chala ke check kar lein.

"Yeh sab clear ho jaye to bill aur kaam dono pakka kar dete hain.
Dhanyavaad ji."
