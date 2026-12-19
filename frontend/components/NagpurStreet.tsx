export default function NagpurStreet({bike}:{bike:boolean}){
 return <svg fill="none" className="street" viewBox="0 0 1820 415" aria-hidden="true">
<defs>
 <linearGradient id="paint" x2="0" y2="1"><stop stopColor="#51bba7"/><stop offset=".32" stopColor="#12927f"/><stop offset="1" stopColor="#00554e"/></linearGradient>
 <linearGradient id="glass" x2=".9" y2=".8"><stop stopColor="#479b94"/><stop offset="1" stopColor="#10383e"/></linearGradient>
 <linearGradient id="sun" x2="0" y2="1"><stop stopColor="#ffcb91"/><stop offset="1" stopColor="#ffeace"/></linearGradient>
 <linearGradient id="road" x2="0" y2="1"><stop stopColor="#bbd9cf"/><stop offset="1" stopColor="#e2f0e7"/></linearGradient>
 <pattern id="win" width="14" height="17" patternUnits="userSpaceOnUse"><rect width="8" height="12" fill="#eef8ee"/></pattern>
 <pattern id="train" width="40" height="26" patternUnits="userSpaceOnUse"><rect x="1" y="3" width="35" height="17" rx="3" fill="#498984"/><path d="M19 3v17" stroke="#ceeee3" strokeWidth="2"/></pattern>
 <g id="block"><path fill="#aed6c9" d="M0 0h57v180H0z"/><path fill="#8dc3b8" d="M57 0l29 13v167H57z"/><path fill="url(#win)" d="M4 7h48v168H4z"/></g>
 <g id="tree"><path fill="#53a48a" d="M-33 0Q-44-19-24-32Q-24-64-1-72Q23-85 29-45Q50-39 38-11Q36 0 17 0Z"/><path fill="#248674" d="M0-72Q20-79 29-45Q50-39 38-11Q36 0 17 0H-11Q15-19 0-72"/><path d="M1 26V-46M1-12l-16-14M2-23l13-13" stroke="#17665c" strokeWidth="4" strokeLinecap="round"/></g>
 <g id="wheel"><circle r="45" fill="#122d32"/><circle r="34" fill="#263f44" stroke="#101e26" strokeWidth="5"/><circle r="26" fill="#c3d9d7"/><path d="M0-22V22M-22 0H22M-15-15L15 15M-15 15L15-15" stroke="#355357" strokeWidth="8"/><circle r="10" fill="#749596"/><circle r="6" fill="#e5f4ed"/></g>
<g id="nagpurSkyline">
<path fill="#cde8db" d="M0 210h46v-33h53v-34h38v58h24v-69h69v59h38v-44h28v19h61v12h63v-58h37v39h49v-10h137v-22h50v-25h40v86h20v-57h22v-30h60v60h42V85h49v45h74v165H0Z"/>
<g opacity=".75"><use href="#block" transform="translate(195 154) scale(.78)"/><use href="#block" transform="translate(441 117) scale(.8)"/><use href="#block" transform="translate(799 140)"/><use href="#block" transform="translate(900 84) scale(1.2)"/></g>
</g>
<g id="nagpurTrees">
<g fill="#7dbfa6"><path d="M0 278q12-49 61-25 18-36 66-2 40-37 63 4 30-28 56-3h359q27-44 72-6 44-43 85-1 51-53 107-4 36-27 68-9 29-30 63-9v75H0z"/></g>
<use href="#tree" transform="translate(78 245) scale(1.6)"/><use href="#tree" transform="translate(4 260) scale(1.15)"/><use href="#tree" transform="translate(150 271) scale(.85)"/><use href="#tree" transform="translate(837 251) scale(1.45)"/><use href="#tree" transform="translate(908 266) scale(1.12)"/>
</g>
</defs>
<use href="#nagpurSkyline" transform="translate(1840 0) scale(-1 1)"/>
<use href="#nagpurSkyline"/>
<circle cx="586" cy="162" r="130" fill="url(#sun)"/>
<path className="clouds" fill="#fff" d="M264 102q6-17 30-14 21-36 53 1 28-6 38 13zM669 58q13-17 33-14 35-47 67 0 35-3 44 14zM59 139q8-17 30-15 21-34 53 1 25-6 39 14z"/>
<path d="M386 54q11-4 18 6 3-9 14-11m-65 27q9-4 15 4 3-8 12-9m346 22q11-4 18 5 3-9 14-10" stroke="#6a9e91" strokeWidth="3" strokeLinecap="round"/><g transform="translate(585 187)">
<path d="M0-124v55m-13-39h26m-31 9h36m-41 10h46" stroke="#5f9d92" strokeWidth="5"/>
<path d="M-16-81h32v20h-32z" fill="#76aca2"/>
<path d="M-89 14a89 89 0 0 1 178 0" fill="#fdf6db" stroke="#7daf9f" strokeWidth="3"/>
<path d="M0-74Q60-54 53 13H88Q87-65 0-74" fill="#a1cdc0"/>
<path d="M-97 8H97v62H-97z" fill="#85b8aa"/><path d="M-100 11h200m-201 15h202" stroke="#f6f4dc" strokeWidth="7"/>
</g><g transform="translate(0 8) rotate(-3 0 205)">
<path d="M0 221h1820v18H0zM92 239h30v89H92zm260 0h30v89h-30zm339 0h30v89h-30zm209 0h30v89h-30zm290 0h30v89h-30zm300 0h30v89h-30zm270 0h30v89h-30z" fill="#70aa9d"/>
<path d="M0 219h1820" stroke="#b0d6c9" strokeWidth="8"/>
<g className="railcar"><path d="M62 212l16-24q5-9 27-9h354q18 0 30 14l15 19z" fill="#fffdf2" stroke="#6ca699" strokeWidth="2"/>
<path d="M88 182h370v24H88z" fill="url(#train)"/><path d="M64 210h437" stroke="#ef8554" strokeWidth="5"/><path fill="#307971" d="M465 182l13 22h17l-13-15zM85 184l-15 20h13l13-22z"/><path d="M206 180v33m138-33v33" stroke="#81bbb0" strokeWidth="5"/></g></g>
<use href="#nagpurTrees" transform="translate(1820 0) scale(-1 1)"/>
<use href="#nagpurTrees"/>
<path d="M0 282h1820v133H0z" fill="url(#road)"/><path stroke="#fff" strokeWidth="6" d="M0 292h1820M206 306L37 415M636 306l122 109m36-109 184 109M0 385h1820"/>
<path d="M0 279h1820" stroke="#568f85" strokeWidth="7" strokeDasharray="33 23"/>
<g transform="translate(731 115)">
<rect width="9" height="186" x="-4" fill="#28544f"/><rect x="-45" y="-46" width="90" height="92" rx="15" fill="#0c6258"/><rect x="-39" y="-40" width="78" height="80" rx="11" stroke="white" strokeWidth="3"/><path fill="#fff" fillRule="evenodd" d="M-16-25H5a18 18 0 010 36h-9v15h-12zm12 10V1H5a8 8 0 000-16Z"/>
</g>
<path d="M1020 306l220 109m55-109 245 109m63-109 215 95" stroke="#fff" strokeWidth="6"/>
<g className="dropPin"><g transform="translate(382 58)"><path d="M0 68C-9 49-43 20-43-2A43 43 0 0143-2C43 20 9 49 0 68" fill="#ef672e"/><circle cy="-3" r="17" fill="#fff8e7"/><path d="M0 76v46" stroke="#ef672e" strokeWidth="4" strokeDasharray="5 7"/></g></g>
<g key={bike?'bike':'car'} className="arrive">
{bike?<g transform="translate(137 130)">
<ellipse cx="265" cy="228" rx="218" ry="15" fill="#215950" opacity=".23"/>
<use className="spinningWheel" href="#wheel" x="139" y="188"/><use className="spinningWheel" href="#wheel" x="392" y="188"/>
<path d="M392 188 349 49l-46-6" stroke="#203c3c" strokeWidth="13" strokeLinecap="round"/>
<path d="M141 187H308Q342 155 351 116L320 64 370 57 393 132Q354 148 331 201H141Z" fill="#da501e" stroke="#9e3c18" strokeWidth="4"/>
<path d="M72 171Q66 134 129 99L230 102Q264 118 242 175L225 188H191Q167 124 96 179Z" fill="#fb803a" stroke="#b74614" strokeWidth="4"/>
<path d="M108 101Q88 76 113 75L221 82Q247 88 243 105Z" fill="#143d3c"/>
<path d="M349 33h31q12 18-1 35h-45q-14-24 15-35M348 156q34-48 92-10l-3 10q-43-17-88 11Z" fill="#ff913e" stroke="#bf5120" strokeWidth="4"/>
<ellipse cx="380" cy="50" rx="7" ry="15" fill="#fff6c6"/>
<path d="M335 43 321 9" stroke="#153e3b" strokeWidth="5"/><ellipse cx="315" cy="9" rx="16" ry="10" fill="#123a3b"/>
<path d="M120 126h78m-66 12h57" stroke="#ffcf88" strokeWidth="5" strokeLinecap="round"/>
<rect x="76" y="173" width="109" height="25" rx="12" fill="#24484a"/>
</g>:<g transform="translate(139 128)">
<ellipse cx="262" cy="226" rx="258" ry="18" fill="#326a62" opacity=".26"/>
<path d="M19 185l23-76 47-24 86-50 135 3 94 65 93 41 10 44-9 21H25Z" fill="#132e33"/>
<use className="spinningWheel" href="#wheel" x="112" y="189"/><use className="spinningWheel" href="#wheel" x="416" y="189"/>
<path d="M14 181L19 118Q21 104 40 96L96 78 153 34Q171 23 211 22L298 24Q336 26 359 47L420 102 483 118Q514 127 516 159L512 183 501 193H467Q465 134 415 134Q362 135 362 193H166Q163 134 112 134Q60 135 58 193H27Z" fill="url(#paint)" stroke="#07574f" strokeWidth="3"/>
<path d="M82 97L160 41Q170 34 210 32L294 34Q326 36 346 52L401 102Z" fill="url(#glass)" stroke="#163e40" strokeWidth="6" strokeLinejoin="round"/>
<path d="M102 89l67-45 30-4-60 51zm143 5 60-54 15 5-55 49z" fill="#95d6ca" opacity=".32"/>
<path d="M218 32l-4 68M329 46l47 55" stroke="#132f35" strokeWidth="11"/><path d="M214 102v74m149-70-16 72M86 101l28 24" stroke="#085e56" strokeWidth="2"/>
<path d="M86 104l330 5m-246 69h181" stroke="#81d4b8" strokeWidth="3"/>
<path d="M147 117h23m70 1h24" stroke="#c8ece0" strokeWidth="5" strokeLinecap="round"/>
<path d="M350 98q-9-19-1-22h22q11 0 12 14l-17 8z" fill="#006058" stroke="#173f3d" strokeWidth="3"/>
<path d="M22 116l58-6-20 22H18" fill="#fa7245"/><path d="M24 120l34-3" stroke="#ffdec0" strokeWidth="4"/>
<path d="M445 121l51 7 14 15-41-4z" fill="#fffee3"/><path d="M474 158l42-4-4 29-35 2z" fill="#17383c"/><path d="M478 172h32" stroke="#bde5db" strokeWidth="4"/>
<path d="M172 191h184M20 186h34M473 194h34" stroke="#233d40" strokeWidth="8"/>
</g>}
</g></svg>;
}
