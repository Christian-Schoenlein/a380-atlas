"""Original miniatures for the A380 seatback. Bar and beat indices start at zero."""
from studio import Studio, pitch

TITLES = ('Cabin Lights','Over Labrador','Final Approach')


def line(s, bar, phrase, kind, level, pan, send, echo, shift=0):
    for item in phrase.split():
        beat, key, hold, *accent = item.split(':')
        touch = float(accent[0]) if accent else 1
        s.note(bar,float(beat),kind,pitch(key)+shift,float(hold),level*touch,pan,send,echo)


def cabin_lights():
    s = Studio(1,74,32,tail=3.25)
    # Eb major. AABA with a pedal introduction and a short plagal coda.
    chords = {
        'E':'Eb2 Bb2 G3 Bb3 D4 F4', 'G':'G2 D3 F3 Bb3 D4 G4',
        'A':'Ab2 Eb3 G3 C4 Eb4 Bb4','A6':'Ab2 Eb3 F3 Bb3 C4 Eb4',
        'C':'C2 G2 Eb3 Bb3 D4 G4', 'F':'F2 C3 Ab3 C4 Eb4 G4',
        'B':'Bb1 F2 Ab3 C4 Eb4 G4', 'B7':'Bb1 F2 Ab3 C4 D4 G4',

        'Db':'Db2 Ab2 F3 Ab3 C4 Eb4','Am':'Ab2 Eb3 Gb3 Cb4 Eb4 F4',
        'End':'Eb2 Bb2 G3 C4 F4 Bb4'
    }
    changes = ('E G A A6 C F B B7  E G A A6 C F B B7  '
               'F G C C Db A F B7  E G A Am C F B End').split()
    melody = [
        '1.56:G4:1.55 3.08:Bb4:.72:.86 3.62:C5:.34:.71',
        '0:D5:1.16 1.53:Bb4:.67:.8 2.54:G4:1.17:.83',
        '.55:Eb5:1.24 2.05:D5:.4:.74 2.57:C5:.85 3.58:Bb4:.42:.72',
        '0:G4:1.63 2.59:F4:.45:.68 3.08:Eb4:.67:.71',
        '0:D4:.38:.66 .53:Eb4:.52:.74 1.09:G4:1.3 2.62:Bb4:.55 3.56:D5:.39:.72',
        '0:C5:1.38 1.56:Ab4:.63:.84 2.52:G4:1.22:.73',
        '.53:F4:.44:.75 1:Bb4:1.14 2.52:Ab4:.42:.81 3:F4:.78:.73',
        '0:D4:1.85 2.55:F4:.45:.59 3.05:G4:.44:.74 3.57:Bb4:.34:.82',
        '0:G4:1.45 1.58:Bb4:.69 2.53:C5:.45:.83 3:Eb5:.77',
        '.07:D5:1.01 1.56:Bb4:.62:.8 2:G4:.85:.77 3.57:F4:.39:.6',
        '0:Eb4:.48 .56:G4:.96 1.56:Bb4:.84 2.56:C5:1.21',
        '.52:Bb4:.83 1.57:G4:.38:.7 2:F4:1.4:.74',
        '.54:Eb4:.3:.76 1:G4:.48 1.53:Bb4:.65 2.54:D5:.71 3.57:F5:.34:.83',
        '0:Eb5:1.43 1.59:C5:.58:.7 2.55:Ab4:1.29:.87',
        '0:G4:.9 1.56:F4:.42:.74 2:Eb4:1.07:.79',
        '.58:D4:1.51 3.57:F4:.33:.66',
        '0:Ab4:1.82 2.57:C5:.45:.79 3:Eb5:.84',
        '0:D5:.81 .99:Bb4:1.17 2.57:G4:.76:.87',
        '.56:G4:.84 1.57:Eb5:1.16 3.05:D5:.82:.8',
        '0:C5:2.55 3.55:Bb4:.36:.8',
        '0:Ab4:.82 .99:C5:.48 1.54:Eb5:.79 2.55:F5:1.34',
        '0:Eb5:1.4 1.54:C5:.56:.82 2.58:Bb4:1.09:.78',
        '0:Ab4:.81 1:G4:.41:.83 1.57:F4:.75 2.59:Eb4:1.31',
        '.57:D4:1.73 2.53:F4:.49:.76 3:Bb4:.87',
        '0:G4:1.35 1.53:Bb4:.61 2.54:C5:.45:.81 3:Eb5:.84',
        '.05:D5:.95 1.57:Bb4:.68:.78 2.52:G4:1.21',
        '.52:Eb5:1.14 2:D5:.42:.77 2.54:C5:1.02',
        '.07:Cb5:1.75 2.51:Ab4:.66 3.55:Gb4:.29:.62',
        '0:G4:1.28 1.53:Eb4:.66:.81 2.56:D4:1.1:.7',
        '0:C4:.8 1:Eb4:.39:.7 1.55:F4:.73:.81 2.53:Ab4:1.08',
        '.05:G4:.82 1.54:F4:.98:.83 2.61:D4:.87:.74',
        '.1:Eb4:3.26:.9 1.57:G4:2.22:.65 2.07:Bb4:1.88:.53 2.66:Eb5:1.35:.4'
    ]
    for b, name in enumerate(changes):
        root, fifth, *voicing = chords[name].split()
        energy = (.78, .93, 1, .95, .85, 1, 1.02, .78)[b//4]
        groove = 4<=b<30
        s.chord(b,0,'tine',voicing,1.27 if groove else 2.75,.194*energy,.49,.021,.23)
        s.note(b,0,'bass',root,1.6 if groove else 2.88,.446*energy,0,.032)
        if b not in (7,15,23,30,31):
            s.chord(b,2.52 if b%2==0 else 2.01,'tine',voicing[1:],.77,.135*energy,.48,.017,.24)
            s.note(b,2.05 if b%2==0 else 2.56,'bass',fifth,.7,.318*energy,0,.04)
        if groove and b%2 and b!=23:
            target = pitch(chords[changes[b+1]].split()[0])
            s.note(b,3.54,'bass',target-1,.37,.31,0,.031)
        if b>=8 and b<29:
            s.chord(b,0,'pad',voicing[:3],3.64,.077,.76,.045,.36)
        if b in (7,15,22,23,30):
            s.swell(b,3.95,.027)
        line(s,b,melody[b],'tine',.455*energy,.115,.31,.146)
        if 8<=b<16 or 21<=b<28:
            for i, t in enumerate((.57,1.56,2.56,3.56)):
                if (b+i)%3:
                    s.note(b,t,'pluck',pitch(voicing[i])+12,.66,.097,-.48,.29,.18)
        if groove:
            for t in ((0,1.57,2.5) if b%2==0 else (0,2.05)):
                s.drums_at(b,t,'kick',.43 if t==0 else .30,0,.025,.052)
            for t in (1.03,3.03):
                s.drums_at(b,t,'rim',.137,.15,.23)
            for i in range(8):
                t = i//2+.56*(i%2)
                s.drums_at(b,t,'hat' if i!=7 else 'sweep',.069 if i%2 else .036,-.34,.14)
            if b%4==3:
                s.drums_at(b,2.61,'rim',.057,.26,.23)
    return s.finish(2.24,.75,.86)


def over_labrador():
    s = Studio(2,68,40,beats=3,tail=5)
    # Two bars per breath. The low viola introduces the theme, answered
    # by glass a tenth above. The middle passage hangs on the open fifth.
    harmony = [
        'D2 A2 D3 F#3 A3 E4','D2 A2 C#3 E3 A3 F#4',
        'B1 F#2 D3 F#3 A3 E4','G2 D3 B3 D4 F#4 A4',
        'D2 A2 F#3 A3 D4 E4','A1 E2 C#3 A3 B3 E4',
        'G2 D3 B3 D4 F#4 A4','E2 B2 G3 B3 D4 F#4',
        'B1 F#2 D3 A3 C#4 F#4','A1 E2 C#3 A3 D4 E4',
        'G2 D3 B3 D4 A4 C#5','D2 A2 F#3 A3 D4 F#4',
        'E2 B2 G3 D4 F#4 A4','B1 F#2 D3 A3 E4 F#4',
        'G2 D3 B3 D4 F#4 A4','A1 E2 C#3 A3 B3 E4',
        'D2 A2 F#3 A3 D4 E4','G2 D3 B3 D4 F#4 A4',
        'D2 A2 E3 A3 C#4 E4','D2 A2 D3 F#3 A3 E4'
    ]
    cantus = [
        '', '3:A3:2.4:.66', '0:B3:3.3 3.5:A3:1.75:.7', '0:F#3:2.5 2.8:E3:1.6 4.5:D3:1.35:.8',
        '0:A3:3.9 4.25:F#3:1.5:.74','0:E3:4.7:.9',
        '.5:D4:2.4 3:B3:1.86 5:A3:.89:.7','0:G3:2.1 2:F#3:1.6 3.7:E3:1.98:.78',
        '0:F#3:2.6 2.75:A3:1.27 4.35:B3:1.6','0:C#4:2.14 2:D4:1.54 3.5:E4:2.47',
        '0:D4:3.1 3.45:B3:1.15:.8 4.75:A3:1.15:.8','0:A3:2.4 2.62:F#3:2.13',
        '0:G3:2.13 2:B3:1.62 3.74:D4:2.1','0:F#4:2.83 3:E4:1.5 4.5:D4:1.3',
        '0:B3:2.5 2.72:A3:1.3 4:F#3:1.9','0:E3:3.17 3.6:E4:2.2:.69',
        '0:D4:3.28 3.5:A3:1.93:.8','0:B3:2.8 3:A3:1.36:.77 4.5:F#3:1.26:.67',
        '0:E3:3.14 4:A2:1.26:.67','0:D3:4.83:.83'
    ]
    glass = [
        '2.5:A4:2.8:.61','1:E5:2.3:.85 4.6:C#5:1.7:.6','1.5:F#5:1.76:.71 4.9:E5:1.25:.55',
        '2:D5:2.22:.73','1.5:A4:1.8 3:E5:1.64:.8 4.66:F#5:1.41:.82',
        '.3:C#5:2.1 3:B4:1.6:.8 4.5:A4:1.4:.78','1.15:F#5:1.37:.87 3.5:E5:1.5:.7',
        '0:B4:1.42 2:D5:1.88:.84 4.4:A4:1.26:.65','1.48:F#4:2.3:.79','2.3:E5:2.08:.58',
        '1:A5:2.24:.66 4:C#5:1.91:.61','1:D5:1.3:.77 3.53:A4:1.54',
        '1.27:B4:1.6 3:F#5:1.27:.89 4.46:E5:1.22:.8','1:D5:1.47:.89 3.7:A4:1.4:.82',
        '0:B4:1.51 2:D5:1.2:.69 3.6:F#5:1.41:.84','1:E5:2.65 4.5:C#5:1.35:.73',
        '1.5:A4:1.8 3:E5:1.64:.73 4.66:F#5:1.41:.68','1:D5:2.47:.83 4:B4:1.56:.63',
        '1:A4:2.38:.58 3.5:E5:1.64:.68','1:D5:2.83:.67'
    ]
    for i, chord in enumerate(harmony):
        b = i*2
        keys = chord.split()
        swell = [.48,.6,.77,.81,.82,.86,.92,.72,.68,.75,.9,.82,.99,1,.98,.89,.83,.76,.62,.56][i]
        s.chord(b,0,'pad',keys[1:],5.34,.213*swell,.75,.059,.59)
        s.note(b,0,'pad',keys[0],5.69,.325*swell,0,.2)
        line(s,b,cantus[i],'bow',.388*swell,-.12,.53,.085)
        line(s,b,glass[i],'glass',.255,.17,.74,.36)
        if 4<=i<=7 or 10<=i<=16:
            for j, k in enumerate([2,3,4,5,4,3]):
                s.note(b,j+.41,'glass',keys[k],1.44,.066*swell,(-1)**j*.48,.6,.32)
        if 8<=i<=16:
            s.note(b,.7,'bow',pitch(keys[1])+12,4.52,.111*swell,.52,.62)
        if i in (0,3,7,9,13,16,18):
            s.swell(b,6.6,.013)
    return s.finish(4.87,1.5,2.38)


def final_approach():
    s = Studio(3,100,48,tail=3)
    chords = {
        'F':'F#2 C#3 A3 C#4 E4 G#4','D':'D2 A2 F#3 A3 C#4 E4',
        'A':'A1 E2 E3 A3 B3 C#4','E':'E2 B2 G#3 B3 C#4 E4',
        'C':'C#2 G#2 E3 G#3 B3 E4','B':'B1 F#2 D3 F#3 A3 C#4',
        'G':'G#1 E2 E3 G#3 B3 E4','H':'A1 E2 A3 C#4 E4 B4'
    }
    # Eight-bar refrain, a four-bar suspended breakdown and a return in
    # the upper register. Bass changes the inversion on the final pass.
    changes = 'FDAE FDAE FDAE DBCE FDAE DACB BDFF DDEE FDAE DACE BDAG FDAH'
    changes = changes.replace(' ','')
    refrain = [
        '.5:C#5:.68 1.28:E5:.43:.77 1.78:F#5:1.04 3.28:E5:.41:.73',
        '0:C#5:.82 1:A4:.49:.76 1.78:F#4:1.21:.81',
        '.51:B4:.44:.75 1:C#5:1.09 2.51:E5:.41:.84 3:C#5:.66:.78',
        '0:B4:1.77 2.76:G#4:.42:.8 3.26:A4:.58:.69',
        '.48:C#5:.67 1.27:E5:.41:.74 1.76:F#5:1.24 3.24:A5:.48:.71',
        '0:F#5:.77 1:E5:.51:.8 1.79:C#5:1.06',
        '.53:A4:.53 1.26:B4:.45:.73 1.77:C#5:.98 3.01:B4:.58:.74',
        '0:G#4:1.26 1.78:E4:1.11:.74'
    ]
    reply = [
        '0:F#4:1.49 2.51:A4:.62:.8 3.26:C#5:.48:.87',
        '0:E5:1.18 1.77:C#5:.77 2.77:A4:.86:.75',
        '0:E4:.81 1.26:C#5:.59:.84 2:B4:1.56',
        '.49:G#4:.54 1.26:B4:.77 2.53:E5:1.31',
        '0:F#5:1.42 2.27:E5:.64 3:C#5:.67:.8',
        '0:B4:.96 1.53:A4:1.3:.85',
        '.54:G#4:.67 1.27:E4:.44:.7 1.79:B4:1.06',
        '.53:F#4:.51 1:D4:.66:.79 2.53:C#4:1.02:.66'
    ]
    end = ['0:D5:1.21 1.76:C#5:.54:.8 2.53:B4:.66', '.5:A4:.69 1.25:C#5:.5 2:E5:1.56',
           '0:C#5:1.24 1.76:B4:1.59:.79', '.5:G#4:.54 1.25:B4:.7 2.51:E5:1.11',
           '.5:C#5:.66 1.27:E5:.44:.87 1.78:F#5:1.34', '0:E5:1.48 2:C#5:1.12:.9',
           '0:B4:1.09 1.78:E4:.82:.8 3:G#4:.66:.69', '0:A4:2.99']
    for b,name in enumerate(changes):
        root, fifth, *voicing = chords[name].split()
        energy = (.52,.75,.98,.92,.89,.92,.58,.77,1,.99,.88,.62)[b//4]
        drums = 4<=b<24 or 28<=b<45
        s.chord(b,0,'pad',voicing,3.54,.168*energy,.74,.032,.38)
        if drums:
            s.note(b,0,'bass',root,1.12,.52,0,.03,.0,.002)
            for t,n,length in [(1.52,root,.4),(2.49,pitch(root)+12,.36),(3.25,fifth,.55)]:
                if b%4!=3 or t<3:
                    s.note(b,t,'bass',n,length,.395,0,.047,0,.003)
            for t in (0,1,2,3) if b%8!=7 else (0,1,2):
                s.drums_at(b,t,'kick',.68,0,.032,.33)
            for t in (1.016,3.016):
                s.drums_at(b,t,'snap',.159,.08,.23)
                s.drums_at(b,t+.018,'rim',.067,-.18,.18)
            for i in range(4):
                s.drums_at(b,i+.504,'sweep',.104,-.26,.09)
                if 8<=b<24 or 32<=b<44:
                    s.drums_at(b,i+.776,'hat',.072,.45,.13)
                    if i%2==0:
                        s.drums_at(b,i+.27,'hat',.046,.24,.13)
            if b%8==6:
                s.drums_at(b,3.765,'rim',.108,.39,.2)
        else:
            s.note(b,0,'bass',root,3.45,.385*energy,0,.06)
        if b<24 or 28<=b<47:
            pattern = (0,2,1,3,2,1,0,3) if b%2==0 else (1,3,2,0,3,2,1,2)
            for j,k in enumerate(pattern):
                t = (0,.51,.77,1.52,2.01,2.77,3.25,3.52)[j]
                if (b<4 or b>=44) and j%2:
                    continue
                register = 12 if j in (3,5) else 0
                s.note(b,t,'pluck',pitch(voicing[k])+register,.61,.215*energy*(1 if j%2 else 1.24),
                       (-1)**j*.47,.28,.46,.003)
        if 8<=b<16 or 32<=b<40:
            line(s,b,refrain[b%8],'lead',.321,.08,.29,.26)
            if b>=32:
                line(s,b,refrain[b%8],'pluck',.144,-.26,.31,.36,-12)
        elif 16<=b<24:
            line(s,b,reply[b%8],'lead',.284,-.085,.41,.29)
        elif 40<=b:
            line(s,b,end[b-40],'lead',.301*energy,.08,.31,.29)
        elif b in (3,7,31):
            line(s,b,'2.5:E4:.42 3:G#4:.44:.8 3.52:B4:.41:.74','lead',.211,.1,.32,.38)
        elif 24<=b<30:
            line(s,b,reply[(b-24)%8],'glass',.165,.17,.63,.4)
        if b in (2,6,14,22,26,30,38,43):
            s.swell(b,7.88,.021)
    return s.finish(2.94,.75,.99)
