<img width="1600" height="1040" alt="progressive_extrusion_modes" src="https://github.com/user-attachments/assets/019cc935-e47e-484f-af61-523c274db538" /># Progressive Extrusion

**Progressive Extrusion** is an IngeTrazo plugin that creates a stepped extrusion from one or more selected faces. Define the height, scale, and rotation of each loop independently, then choose the direction in which the extrusion develops.

**Tested with IngeTrazo 0.6.4.2.**

![Up<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<svg
   width="1600"
   height="1040"
   viewBox="0 0 1600 1040"
   role="img"
   aria-labelledby="title description"
   version="1.1"
   id="svg101"
   sodipodi:docname="progressive_extrusion_modes.svg"
   inkscape:version="1.4.2 (f4327f4, 2025-05-13)"
   xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
   xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
   xmlns="http://www.w3.org/2000/svg"
   xmlns:svg="http://www.w3.org/2000/svg"
   xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
   xmlns:cc="http://creativecommons.org/ns#"
   xmlns:dc="http://purl.org/dc/elements/1.1/">
  <sodipodi:namedview
     id="namedview101"
     pagecolor="#ffffff"
     bordercolor="#000000"
     borderopacity="0.25"
     inkscape:showpageshadow="2"
     inkscape:pageopacity="0.0"
     inkscape:pagecheckerboard="0"
     inkscape:deskcolor="#d1d1d1"
     inkscape:zoom="0.43318656"
     inkscape:cx="319.72368"
     inkscape:cy="519.4067"
     inkscape:window-width="1440"
     inkscape:window-height="877"
     inkscape:window-x="-8"
     inkscape:window-y="-8"
     inkscape:window-maximized="1"
     inkscape:current-layer="svg101" />
  <title
     id="title">Progressive Extrusion — Mode Examples</title>
  <desc
     id="description">Three examples of progressive extrusion in IngeTrazo: scaling along the face normal, a subdivided twist along the Z axis, and extrusion along a selected line starting from a 20 percent reference loop.</desc>
  <defs
     id="defs11">
    <linearGradient
       id="background"
       x1="0"
       y1="0"
       x2="1"
       y2="1">
      <stop
         offset="0"
         stop-color="#0b1220"
         id="stop1" />
      <stop
         offset="1"
         stop-color="#121b31"
         id="stop2" />
    </linearGradient>
    <linearGradient
       id="tealTop"
       x1="0"
       y1="0"
       x2="1"
       y2="1">
      <stop
         offset="0"
         stop-color="#85f0dc"
         id="stop3" />
      <stop
         offset="1"
         stop-color="#39b9b4"
         id="stop4" />
    </linearGradient>
    <linearGradient
       id="blueTop"
       x1="0"
       y1="0"
       x2="1"
       y2="1">
      <stop
         offset="0"
         stop-color="#a8d7ff"
         id="stop5" />
      <stop
         offset="1"
         stop-color="#5a91e8"
         id="stop6" />
    </linearGradient>
    <linearGradient
       id="lineTop"
       x1="0"
       y1="0"
       x2="1"
       y2="1">
      <stop
         offset="0"
         stop-color="#f6c982"
         id="stop7" />
      <stop
         offset="1"
         stop-color="#e78b65"
         id="stop8" />
    </linearGradient>
    <linearGradient
       id="twistStroke"
       x1="0"
       y1="0"
       x2="1"
       y2="1">
      <stop
         offset="0"
         stop-color="#4ce0d2"
         id="stop9" />
      <stop
         offset="1"
         stop-color="#b58cff"
         id="stop10" />
    </linearGradient>
    <pattern
       id="grid"
       width="36"
       height="36"
       patternUnits="userSpaceOnUse">
      <path
         d="M36 0H0V36"
         fill="none"
         stroke="#7890b5"
         stroke-opacity=".07"
         stroke-width="1"
         id="path10" />
    </pattern>
    <filter
       id="shadow"
       x="-0.0013043479"
       y="-0.0010810811"
       width="1.0026087"
       height="1.0021622">
      <feDropShadow
         dx="0"
         dy="14"
         stdDeviation="16"
         flood-color="#020611"
         flood-opacity=".38" />
    </filter>
    <marker
       id="arrow"
       markerWidth="10"
       markerHeight="10"
       refX="8"
       refY="5"
       orient="auto">
      <path
         d="M0 0L10 5L0 10Z"
         fill="#f3bd75"
         id="path11" />
    </marker>
    <style
       id="style11">
      text { font-family: &quot;Segoe UI&quot;, Arial, sans-serif; }
      .eyebrow { fill: #8ca4c7; font-size: 13px; font-weight: 700; letter-spacing: 2.4px; }
      .headline { fill: #f3f7ff; font-size: 42px; font-weight: 750; letter-spacing: -.8px; }
      .subhead { fill: #a9bad4; font-size: 17px; }
      .card-title { fill: #f4f7ff; font-size: 19px; font-weight: 700; letter-spacing: .3px; }
      .card-sub { fill: #96a9c5; font-size: 13px; }
      .small { fill: #9eafc9; font-size: 12px; }
      .label { fill: #d7e3f5; font-size: 12px; font-weight: 650; }
      .value { fill: #f4f7ff; font-size: 14px; font-weight: 700; }
      .tiny { fill: #8297b6; font-size: 10px; font-weight: 700; letter-spacing: 1.1px; }
      .card { fill: #111c30; stroke: #2a3a57; stroke-width: 1.2; }
      .loop { fill: #132339; fill-opacity: .38; stroke-width: 2; }
      .wall { stroke: #c9fff4; stroke-opacity: .43; stroke-width: 1.2; }
    </style>
  </defs>
  <rect
     width="1600"
     height="1040"
     fill="url(#background)"
     id="rect11" />
  <rect
     width="1600"
     height="1040"
     fill="url(#grid)"
     id="rect12" />
  <g
     transform="translate(76 58)"
     id="g13">
    <rect
       width="294"
       height="28"
       rx="14"
       fill="#1b2b43"
       stroke="#304665"
       id="rect13" />
    <circle
       cx="16"
       cy="14"
       r="4"
       fill="#4ce0d2"
       id="circle13" />
    <text
       x="30"
       y="18"
       class="eyebrow"
       style="font-size:10px;letter-spacing:1.6px"
       id="text13">INGETRAZO  /  PROGRESSIVE EXTRUSION</text>
  </g>
  <text
     x="76"
     y="145"
     class="headline"
     id="text14">One profile. Many ways to grow.</text>
  <text
     x="78"
     y="178"
     class="subhead"
     id="text15">A visual guide to direction, per-step scale, rotation and the loops between them.</text>
  <g
     transform="translate(1300 72)"
     id="g17">
    <rect
       width="224"
       height="58"
       rx="16"
       fill="#14233a"
       stroke="#304665"
       id="rect15" />
    <text
       x="18"
       y="24"
       class="tiny"
       id="text16">CONFIGURABLE</text>
    <text
       x="18"
       y="43"
       class="label"
       id="text17">loop-by-loop workflow</text>
  </g>
  <!-- Example 1: normal extrusion with changing scale. -->
  <g
     filter="url(#shadow)"
     id="g18">
    <rect
       x="70"
       y="220"
       width="460"
       height="555"
       rx="24"
       class="card"
       id="rect17" />
  </g>
  <g
     id="g43">
    <text
       x="98"
       y="258"
       class="eyebrow"
       style="fill:#4ce0d2"
       id="text18">01  /  NORMAL</text>
    <text
       x="98"
       y="290"
       class="card-title"
       id="text19">Taper, then flare</text>
    <text
       x="98"
       y="313"
       class="card-sub"
       id="text20">The face normal sets the extrusion direction.</text>
    <rect
       x="382"
       y="243"
       width="120"
       height="27"
       rx="13.5"
       fill="#18363d"
       id="rect20" />
    <text
       x="442"
       y="261"
       text-anchor="middle"
       class="tiny"
       style="fill:#78e5d6"
       id="text21">FACE NORMAL</text>
    <g
       class="wall"
       id="g32">
      <polygon
         points="300,565 367,632 354,557 300,503"
         fill="#1d5d69"
         id="polygon21" />
      <polygon
         points="367,632 300,699 300,611 354,557"
         fill="#267b83"
         id="polygon22" />
      <polygon
         points="300,699 233,632 246,557 300,611"
         fill="#174c5a"
         id="polygon23" />
      <polygon
         points="233,632 300,565 300,503 246,557"
         fill="#1c6570"
         id="polygon24" />
      <polygon
         points="300,503 354,557 342,482 300,440"
         fill="#205e70"
         id="polygon25" />
      <polygon
         points="354,557 300,611 300,524 342,482"
         fill="#287c8d"
         id="polygon26" />
      <polygon
         points="300,611 246,557 258,482 300,524"
         fill="#174e62"
         id="polygon27" />
      <polygon
         points="246,557 300,503 300,440 258,482"
         fill="#1d667b"
         id="polygon28" />
      <polygon
         points="300,440 342,482 368,407 300,339"
         fill="#245e83"
         id="polygon29" />
      <polygon
         points="342,482 300,524 300,475 368,407"
         fill="#347fa2"
         id="polygon30" />
      <polygon
         points="300,524 258,482 232,407 300,475"
         fill="#1b506f"
         id="polygon31" />
      <polygon
         points="258,482 300,440 300,339 232,407"
         fill="#236d8c"
         id="polygon32" />
    </g>
    <polygon
       points="300,565 367,632 300,699 233,632"
       fill="#17535d"
       stroke="#6de0d0"
       stroke-width="2"
       id="polygon33" />
    <polygon
       points="300,503 354,557 300,611 246,557"
       class="loop"
       stroke="#58cfc5"
       id="polygon34" />
    <polygon
       points="300,440 342,482 300,524 258,482"
       class="loop"
       stroke="#6cb9ed"
       id="polygon35" />
    <polygon
       points="300,339 368,407 300,475 232,407"
       fill="url(#tealTop)"
       fill-opacity=".92"
       stroke="#b3fff0"
       stroke-width="2.4"
       id="polygon36" />
    <path
       d="M300 565V503M367 632L354 557M300 699V611M233 632L246 557M354 557L342 482M300 611L300 524M246 557L258 482M342 482L368 407M300 524L300 475M258 482L232 407"
       fill="none"
       stroke="#d7fff8"
       stroke-opacity=".5"
       stroke-width="1"
       id="path36" />
    <path
       d="M300 548V365"
       fill="none"
       stroke="#8fe9de"
       stroke-width="1.5"
       stroke-dasharray="4 6"
       marker-end="url(#arrow)"
       id="path37" />
    <text
       x="314"
       y="376"
       class="tiny"
       style="fill:#a8f4e9"
       id="text37">+NORMAL</text>
    <g
       id="g41">
      <rect
         x="386"
         y="617"
         width="94"
         height="25"
         rx="12"
         fill="#192d42"
         id="rect37" />
      <text
         x="433"
         y="634"
         text-anchor="middle"
         class="label"
         id="text38">100% base</text>
      <rect
         x="386"
         y="544"
         width="94"
         height="25"
         rx="12"
         fill="#192d42"
         id="rect38" />
      <text
         x="433"
         y="561"
         text-anchor="middle"
         class="label"
         id="text39">82% · step 1</text>
      <rect
         x="386"
         y="469"
         width="94"
         height="25"
         rx="12"
         fill="#192d42"
         id="rect39" />
      <text
         x="433"
         y="486"
         text-anchor="middle"
         class="label"
         id="text40">65% · step 2</text>
      <rect
         x="386"
         y="394"
         width="102"
         height="25"
         rx="12"
         fill="#192d42"
         id="rect40" />
      <text
         x="437"
         y="411"
         text-anchor="middle"
         class="label"
         id="text41">110% · step 3</text>
    </g>
    <line
       x1="98"
       y1="713"
       x2="502"
       y2="713"
       stroke="#2a3a57"
       id="line41" />
    <text
       x="98"
       y="741"
       class="tiny"
       id="text42">3 HEIGHT STEPS</text>
    <text
       x="502"
       y="741"
       text-anchor="end"
       class="small"
       id="text43">scale is relative to the original</text>
  </g>
  <!-- Example 2: rotation around the Z extrusion axis with inserted loops. -->
  <g
     filter="url(#shadow)"
     id="g44">
    <rect
       x="570"
       y="220"
       width="460"
       height="555"
       rx="24"
       class="card"
       id="rect43" />
  </g>
  <g
     id="g65">
    <text
       x="598"
       y="258"
       class="eyebrow"
       style="fill:#a78bfa"
       id="text44">02  /  ROTATION</text>
    <text
       x="598"
       y="290"
       class="card-title"
       id="text45">Twist with a smoother turn</text>
    <text
       x="598"
       y="313"
       class="card-sub"
       id="text46">User-set loops interpolate between rotation steps.</text>
    <rect
       x="895"
       y="243"
       width="105"
       height="27"
       rx="13.5"
       fill="#292443"
       id="rect46" />
    <text
       x="947"
       y="261"
       text-anchor="middle"
       class="tiny"
       style="fill:#c5a9ff"
       id="text47">Z AXIS</text>
    <path
       d="M800 582L800 528L816 490L830 458L839 431L842 364"
       fill="none"
       stroke="url(#twistStroke)"
       stroke-width="3"
       id="path47" />
    <path
       d="M842 624L842 570L839 545L830 518L816 486L800 448"
       fill="none"
       stroke="#75cfff"
       stroke-width="3"
       id="path48" />
    <path
       d="M800 666L800 612L784 568L770 518L761 463L758 406"
       fill="none"
       stroke="#738cff"
       stroke-width="3"
       id="path49" />
    <path
       d="M758 624L758 570L761 513L770 458L784 408L800 364"
       fill="none"
       stroke="#b58cff"
       stroke-width="3"
       id="path50" />
    <polygon
       points="800,582 842,624 800,666 758,624"
       fill="#15283a"
       fill-opacity=".65"
       stroke="#6ee5d5"
       stroke-width="2"
       id="polygon50" />
    <polygon
       points="800,528 842,570 800,612 758,570"
       fill="#16293f"
       fill-opacity=".45"
       stroke="#6ee5d5"
       stroke-width="2"
       id="polygon51" />
    <polygon
       points="816,490 839,545 784,568 761,513"
       fill="#1b2944"
       fill-opacity=".45"
       stroke="#8ed8eb"
       stroke-width="1.7"
       stroke-dasharray="5 4"
       id="polygon52" />
    <polygon
       points="830,458 830,518 770,518 770,458"
       fill="#1b2944"
       fill-opacity=".45"
       stroke="#9cacee"
       stroke-width="1.7"
       stroke-dasharray="5 4"
       id="polygon53" />
    <polygon
       points="839,431 816,486 761,463 784,408"
       fill="#1b2944"
       fill-opacity=".45"
       stroke="#b58cff"
       stroke-width="1.7"
       stroke-dasharray="5 4"
       id="polygon54" />
    <polygon
       points="842,364 800,448 758,406 800,364"
       fill="url(#blueTop)"
       fill-opacity=".65"
       stroke="#d8c2ff"
       stroke-width="2.2"
       id="polygon55" />
    <g
       fill="#d8c2ff"
       stroke="#111c30"
       stroke-width="2"
       id="g60">
      <circle
         cx="800"
         cy="582"
         r="4"
         id="circle55" />
      <circle
         cx="800"
         cy="528"
         r="4"
         id="circle56" />
      <circle
         cx="816"
         cy="490"
         r="4"
         id="circle57" />
      <circle
         cx="830"
         cy="458"
         r="4"
         id="circle58" />
      <circle
         cx="839"
         cy="431"
         r="4"
         id="circle59" />
      <circle
         cx="842"
         cy="364"
         r="4"
         id="circle60" />
    </g>
    <path
       d="M887 398V551"
       fill="none"
       stroke="#a78bfa"
       stroke-width="1.4"
       stroke-dasharray="3 5"
       id="path60" />
    <text
       x="900"
       y="428"
       class="tiny"
       style="fill:#c5a9ff"
       id="text60">3 EXTRA</text>
    <text
       x="900"
       y="444"
       class="tiny"
       style="fill:#c5a9ff"
       id="text61">LOOPS</text>
    <text
       x="900"
       y="467"
       class="small"
       id="text62">22.5° each</text>
    <text
       x="900"
       y="487"
       class="small"
       id="text63">0° → 90°</text>
    <line
       x1="598"
       y1="713"
       x2="1002"
       y2="713"
       stroke="#2a3a57"
       id="line63" />
    <text
       x="598"
       y="741"
       class="tiny"
       id="text64">3 SUBDIVISIONS</text>
    <text
       x="1002"
       y="741"
       text-anchor="end"
       class="small"
       id="text65">loops appear only when rotation changes</text>
  </g>
  <!-- Example 3: selected-line direction with a pre-scaled start loop. -->
  <g
     filter="url(#shadow)"
     id="g66">
    <rect
       x="1070"
       y="220"
       width="460"
       height="555"
       rx="24"
       class="card"
       id="rect65" />
  </g>
  <g
     id="g90">
    <text
       x="1098"
       y="258"
       class="eyebrow"
       style="fill:#f1b878"
       id="text66">03  /  LINE DIRECTION</text>
    <text
       x="1098"
       y="290"
       class="card-title"
       id="text67">Start small, expand along a line</text>
    <text
       x="1098"
       y="313"
       class="card-sub"
       id="text68">The selected edge defines the positive direction.</text>
    <rect
       x="1386"
       y="243"
       width="116"
       height="27"
       rx="13.5"
       fill="#3a2a27"
       id="rect68" />
    <text
       x="1444"
       y="261"
       text-anchor="middle"
       class="tiny"
       style="fill:#f3bd75"
       id="text69">SELECTED LINE</text>
    <path
       d="M1160 674L1467 376"
       fill="none"
       stroke="#f3bd75"
       stroke-width="2"
       stroke-dasharray="7 7"
       marker-end="url(#arrow)"
       id="path69" />
    <circle
       cx="1160"
       cy="674"
       r="5"
       fill="#f3bd75"
       id="circle69" />
    <text
       x="1112"
       y="692"
       class="tiny"
       style="fill:#f3bd75"
       id="text70">LINE START</text>
    <g
       class="wall"
       id="g81">
      <polygon
         points="1180,638 1192,650 1314,575 1260,521"
         fill="#81594b"
         fill-opacity=".88"
         id="polygon70" />
      <polygon
         points="1192,650 1180,662 1260,629 1314,575"
         fill="#b46b52"
         fill-opacity=".86"
         id="polygon71" />
      <polygon
         points="1180,662 1168,650 1206,575 1260,629"
         fill="#744b45"
         fill-opacity=".92"
         id="polygon72" />
      <polygon
         points="1168,650 1180,638 1260,521 1206,575"
         fill="#8d5d4d"
         fill-opacity=".86"
         id="polygon73" />
      <polygon
         points="1260,521 1314,575 1394,500 1340,446"
         fill="#8b6048"
         id="polygon74" />
      <polygon
         points="1314,575 1260,629 1340,554 1394,500"
         fill="#c17b57"
         id="polygon75" />
      <polygon
         points="1260,629 1206,575 1286,500 1340,554"
         fill="#744d43"
         id="polygon76" />
      <polygon
         points="1206,575 1260,521 1340,446 1286,500"
         fill="#9c694d"
         id="polygon77" />
      <polygon
         points="1340,446 1394,500 1460,425 1420,385"
         fill="#9a6348"
         id="polygon78" />
      <polygon
         points="1394,500 1340,554 1420,465 1460,425"
         fill="#d0875f"
         id="polygon79" />
      <polygon
         points="1340,554 1286,500 1380,425 1420,465"
         fill="#795042"
         id="polygon80" />
      <polygon
         points="1286,500 1340,446 1420,385 1380,425"
         fill="#a96c4e"
         id="polygon81" />
    </g>
    <polygon
       points="1180,638 1192,650 1180,662 1168,650"
       fill="url(#lineTop)"
       stroke="#ffe0a6"
       stroke-width="2"
       id="polygon82" />
    <polygon
       points="1260,521 1314,575 1260,629 1206,575"
       fill="#cf8a61"
       fill-opacity=".75"
       stroke="#ffd19a"
       stroke-width="2"
       id="polygon83" />
    <polygon
       points="1340,446 1394,500 1340,554 1286,500"
       fill="#df9a6b"
       fill-opacity=".75"
       stroke="#ffe0a6"
       stroke-width="2"
       id="polygon84" />
    <polygon
       points="1420,385 1460,425 1420,465 1380,425"
       fill="url(#lineTop)"
       fill-opacity=".88"
       stroke="#ffe0a6"
       stroke-width="2.2"
       id="polygon85" />
    <text
       x="1151"
       y="620"
       class="tiny"
       style="fill:#ffd19a"
       id="text85">20%</text>
    <text
       x="1284"
       y="553"
       class="tiny"
       style="fill:#ffe0a6"
       id="text86">100%</text>
    <text
       x="1400"
       y="409"
       class="tiny"
       style="fill:#ffe0a6"
       id="text87">60%</text>
    <g
       id="g89">
      <rect
         x="1100"
         y="710"
         width="155"
         height="28"
         rx="14"
         fill="#332a2b"
         id="rect87" />
      <text
         x="1177"
         y="729"
         text-anchor="middle"
         class="label"
         id="text88">Initial reference: 20%</text>
      <rect
         x="1265"
         y="710"
         width="237"
         height="28"
         rx="14"
         fill="#332a2b"
         id="rect88" />
      <text
         x="1383"
         y="729"
         text-anchor="middle"
         class="label"
         id="text89">Step scales stay relative to 100%</text>
    </g>
  </g>
  <!-- Shared control legend. -->
  <g
     id="g101">
    <rect
       x="70"
       y="815"
       width="1460"
       height="158"
       rx="24"
       fill="#111c30"
       stroke="#2a3a57"
       stroke-width="1.2"
       id="rect90" />
    <text
       x="100"
       y="853"
       class="eyebrow"
       id="text90">HOW TO READ THE STEPS</text>
    <text
       x="100"
       y="883"
       class="card-title"
       style="font-size:17px"
       id="text91">Every row describes the next loop.</text>
    <text
       x="100"
       y="909"
       class="card-sub"
       id="text92">Heights accumulate; scale and rotation describe each loop from the original profile.</text>
    <g
       transform="translate(100 931)"
       id="g94">
      <rect
         width="217"
         height="26"
         rx="13"
         fill="#1a2c42"
         id="rect92" />
      <text
         x="14"
         y="18"
         class="tiny"
         style="fill:#83c9ff"
         id="text93">HEIGHT</text>
      <text
         x="201"
         y="18"
         text-anchor="end"
         class="small"
         id="text94">per step</text>
    </g>
    <g
       transform="translate(329 931)"
       id="g96">
      <rect
         width="267"
         height="26"
         rx="13"
         fill="#1a2c42"
         id="rect94" />
      <text
         x="14"
         y="18"
         class="tiny"
         style="fill:#4ce0d2"
         id="text95">SCALE</text>
      <text
         x="251"
         y="18"
         text-anchor="end"
         class="small"
         id="text96">% of original</text>
    </g>
    <g
       transform="translate(608 931)"
       id="g98">
      <rect
         width="249"
         height="26"
         rx="13"
         fill="#1a2c42"
         id="rect96" />
      <text
         x="14"
         y="18"
         class="tiny"
         style="fill:#b58cff"
         id="text97">ROTATION</text>
      <text
         x="233"
         y="18"
         text-anchor="end"
         class="small"
         id="text98">around extrusion axis</text>
    </g>
    <g
       transform="translate(869 931)"
       id="g100">
      <rect
         width="300"
         height="26"
         rx="13"
         fill="#1a2c42"
         id="rect98" />
      <text
         x="14"
         y="18"
         class="tiny"
         style="fill:#f3bd75"
         id="text99">SUBDIVISIONS</text>
      <text
         x="284"
         y="18"
         text-anchor="end"
         class="small"
         id="text100">user-set on rotation change</text>
    </g>
    <text
       x="1498"
       y="949"
       text-anchor="end"
       class="tiny"
       id="text101">PROGRESSIVE EXTRUSION  /  INGETRAZO</text>
  </g>
  <metadata
     id="metadata101">
    <rdf:RDF>
      <cc:Work
         rdf:about="">
        <dc:title>Progressive Extrusion — Mode Examples</dc:title>
      </cc:Work>
    </rdf:RDF>
  </metadata>
</svg>
loading progressive_extrusion_modes.svg…]()


## Features

- Extrude selected faces or groups containing faces.
- Choose the direction from the combined normal of the selected faces, the **X**, **Y**, or **Z** axis, or one selected edge.
- Configure each step's incremental height, scale, and rotation.
- Set an initial reference scale before the first step. Step scales remain relative to 100% of the original selection.
- Insert a configurable number of intermediate loops when the rotation changes between steps. Height, scale, and rotation are interpolated across those loops.
- Set scale to **0%** to collapse a loop to a point.
- Preserve the selected faces' attributes, including color and material, on the generated geometry.
- Create planar side regions as single faces; warped side quads are triangulated.

## Installation

1. Copy `progressive_extrusion.py` into your IngeTrazo plugins folder:

   ```text
   %APPDATA%\ingetrazo\plugins\
   ```

2. Restart IngeTrazo.
3. Open **Extensions > Progressive Extrusion…**.

## Usage

1. Select one or more faces, or a group containing faces.
2. Choose an extrusion direction:
   - **Face/group average normal** uses the combined normal of the selected faces.
   - **X axis**, **Y axis**, or **Z axis** uses the corresponding world axis.
   - **Selected line** uses one selected edge. Its endpoint order defines the positive direction; select the face geometry as well.
3. Set the **Initial reference scale (%)** if the starting loop should differ from the original size.
4. Configure the step rows:
   - **Height per step** is incremental; heights accumulate along the extrusion.
   - **Scale (% of original)** is the scale of that step's loop relative to the original selection. A value of `100%` is the original size, regardless of the initial reference scale.
   - **Rotation (°)** sets that loop's rotation around the extrusion direction.
5. Set **Loops on rotation change** to control how many additional loops are inserted between steps with different rotations. Set it to `0` for no intermediate loops.
6. Click **Create Progressive Extrusion**. The generated extrusion is added to the scene as a group and selected.

## License

Licensed under the **GNU General Public License v3.0 or later** (`GPL-3.0-or-later`). See the [GNU GPLv3](https://www.gnu.org/licenses/gpl-3.0.html).
