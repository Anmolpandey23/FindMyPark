export default function PlaceArt({kind}:{kind:string}){
 const dark='#153f43',light='#fffbeb',accent='#ff9353';
 return <svg viewBox="0 0 220 116" aria-hidden="true" className="postcard">
 <circle cx="164" cy="41" r="29" fill={light}/>
 <path d="M13 31q2-8 13-7 13-17 26 0 11-1 14 7zm133 25q9-9 17-7 10-13 22 1 9-1 12 6z" fill="white" opacity=".8"/>
 <path d="M0 97V55h24v15h15V39h24v42h21V60h51v16h19V53h19V29h23v38h24v43H0Z" fill="currentColor" opacity=".17"/>
 <path d="M0 97h220v19H0Z" fill="currentColor" opacity=".33"/>
 <path d="M0 108h220" stroke={light} strokeDasharray="19 9" strokeWidth="2"/>
 {kind==='Mall'&&<>
 <path fill="currentColor" d="M27 98V36h92v18h69v44z"/>
 <path fill={dark} d="M28 59h160v35H28z"/>
 {Array.from({length:9},(_,i)=><rect key={i} x={33+i*17} y="63" width="14" height="30" fill={i%3?'#84cec4':light}/>)}
 <path d="M25 53h168v10H25z" fill={accent}/>
 <text x="43" y="50" fontSize="12" letterSpacing="5" fontWeight="bold" fill="white">MALL</text>
 <path d="M74 98V69h47v29" fill={dark}/><path d="M80 98V74h35v24" fill="#9addd4" stroke={light} strokeWidth="2"/>
 </>}
 {kind==='Metro'&&<g transform="rotate(-6 110 67)">
 <path d="M-8 70h240v9H-8zm47 9h12v16H39zm120 0h12v26h-12z" fill={dark}/>
 <g className="tram"><path d="M-20 68V36H148q13 0 24 11l16 21z" fill={light} stroke="currentColor" strokeWidth="2"/>
 <path fill={dark} d="M-20 42h174l21 14H-20Z"/>
 {Array.from({length:7},(_,i)=><rect key={i} x={i*23} y="41" width="4" height="16" fill={light}/>)}
 <path d="M-10 61h187" stroke={accent} strokeWidth="4"/></g></g>}
 {kind==='Rail'&&<>
 <path d="M28 99V44h164v55z" fill="currentColor"/>
 <path d="M25 45h170M25 60h170" stroke={light} strokeWidth="4"/>
 {[36,61,139,164].map(x=><path key={x} d={'M'+x+' 98V79a9 9 0 0 1 18 0v19'} fill={dark}/>)}
 <path fill={light} d="M87 99V32l23-17 23 17v67Z"/>
 <circle cx="110" cy="43" r="12" fill={light} stroke={dark} strokeWidth="3"/>
 <path d="M110 35v8l6 3" fill="none" stroke={dark} strokeWidth="2"/>
 <path d="M96 99V78a14 14 0 0 1 28 0v21" fill={dark}/>
 </>}
 {kind==='Airport'&&<>
 <path d="M38 99l5-52h17l5 52Z" fill={light}/><path d="M31 39h39l-7 15H39Z" fill={dark}/><path d="M51 25v14" stroke={dark} strokeWidth="3"/>
 <path d="M26 39h50" stroke={accent} strokeWidth="5"/>
 <path d="M75 98V72l124-10v36Z" fill="currentColor"/>
 <path d="M75 78l124-10v18H75Z" fill={dark}/>
 <g transform="rotate(-18 132 40)"><path className="plane" fill={dark} d="M84 37l9-1 10 8 23-1-20-21 11-1 29 21 26-1q20 4 2 9h-73Z"/></g></>}
 {kind==='Public'&&<>
 <path d="M34 98V34h154v64Z" fill="currentColor"/>
 {[43,64,85].map(y=><g key={y}><path d={'M29 '+y+'h164'} stroke={light} strokeWidth="5"/><rect x="41" y={y+4} width="138" height="10" fill={dark}/><path stroke="#ffca8c" strokeWidth="2" strokeDasharray="16 17" d={'M49 '+(y+6)+'h125'}/></g>)}
 <rect x="93" y="15" width="34" height="32" rx="6" fill={dark}/><text x="102" y="39" fontWeight="bold" fontSize="22" fill="white">P</text>
 </>}
 {[15,201].map(x=><g key={x}><path d={'M'+x+' 99v-21'} stroke={dark} strokeWidth="4"/><ellipse cx={x} cy="79" rx="12" ry="16" fill="#428774"/></g>)}
 <g className="littleCar"><path d="M5 100V90l10-3 8-9h21l10 10 8 3v9Z" fill={accent}/><path d="M20 87l6-7h16l7 7Z" fill={dark}/><circle cx="17" cy="100" r="6" fill={dark}/><circle cx="50" cy="100" r="6" fill={dark}/></g>
 </svg>;
}
