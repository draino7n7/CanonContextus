#!/usr/bin/env python3
"""
Summer-Autumn (July and August) companion errata and manual-part module for
`05_Proper-of-the-Saints-Summer-Autumn.json` (`division: "sancti"`), keeping
Winter-Spring `missal_sancti_repairs.ERRATA_TEXT` untouched.

Generated deterministically from cached Tesseract 5 hOCR outputs of the pre-1931
Westminster Roman Missal (`romanmissaladapt00unknuoft`, L0570..L0617, pp. 465..510),
exact `dr:<citation>` Scripture range loaders, `missal_aligner` passage restoration,
and scan-verified token patches against the IIIF page images.
"""

from __future__ import annotations

import re
from typing import Dict, List

import missal_sancti_repairs

ManualPart = missal_sancti_repairs.ManualPart

PROTECTED_WORDS = frozenset(
    {
        "zaccaria", "cyril", "methodius", "slavonia", "rufina", "secunda", "gualbert",
        "vallombrosa", "anacletus", "bonaventura", "albano", "carmel", "carmelite",
        "alexius", "camillus", "lellis", "symphorosa", "emiliani", "somascha", "praxedes",
        "magdalen", "apollinaris", "liborius", "christina", "christopher", "pantaleon",
        "nazarius", "celsus", "abdon", "sennen", "loyola", "ignatius", "alphonsus",
        "liguori", "agatha", "redemptorists", "machabees", "dominic", "cajetan",
        "theatines", "donatus", "arezzo", "cyriacus", "largus", "smaragdus", "xystus",
        "felicissimus", "agapitus", "romanus", "tiburtius", "susanna", "hippolytus",
        "cassian", "eusebius", "joachim", "hyacinth", "bernard", "chantal", "fremiot",
        "symphorian", "benizi", "bartholomew", "zephyrinus", "calasanz", "hippo",
        "hermes", "sabina", "adauctus", "raymund", "nonnatus", "germain", "aidan",
        "swithin", "oswald", "helena", "liberian", "barnabites", "lazarist", "vincentian",
        "lateran", "judea", "cades", "libanus", "jericho", "miletus", "ephesus",
        "herodias", "galilee", "zebedee", "thamar", "esron", "aminadab", "naasson",
        "rahab", "booz", "roboam", "abia", "josaphat", "ozias", "joatham", "achaz",
        "ezechias", "manasses", "josias", "jechonias", "salathiel", "zorobabel",
        "abiud", "eliacim", "sadoc", "achim", "eliud", "eleazar", "mathan",
        "befals", "befel", "sta", "dr", "ch", "cl", "fagondez", "laurence", "processus",
        "martinian", "nabor", "felix", "simplicius", "faustinus", "beatrice", "adrian",
        "paul", "peter", "james", "anne", "martha", "clare", "rose", "lima", "stephen",
        "giles", "giustiniani", "venice", "hungary", "gorgonius", "tolentino", "protus",
        "nicomedes", "cornelius", "cyprian", "carthage", "euphemia", "geminianus",
        "cupertino", "januarius", "benevento", "eustace", "villanova", "valencia",
        "mauritius", "linus", "thecla", "justina", "cosmas", "damian", "wenceslas",
        "bohemia", "michaelmas", "michael", "stabat", "transfixion", "scandalise",
        "cleophas", "salome", "simeon", "jerome", "seraphic", "judith", "dolorosa",
        "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv", "xvi", "xvii",
        "remigius", "rheims", "placid", "bruno", "carthusians", "rosary", "dominican",
        "bridget", "denis", "eleutherius", "rusticus", "areopagus", "areopagite",
        "dionysius", "damaris", "borgia", "paulinus", "wilfrid", "callistus", "theresa",
        "hedwige", "luke", "alcantara", "cantius", "hilarion", "ursula", "raphael",
        "tobias", "sara", "chrysanthus", "daria", "evaristus", "simon", "jude",
        "vitalis", "agricola", "borromeo", "winefride", "severus", "severianus",
        "carpophorus", "victorinus", "theodore", "avellino", "tryphon", "respicius",
        "nympha", "tours", "turonis", "menna", "didacus", "diego", "josaphat", "polotsk",
        "gertrude", "edmund", "canterbury", "caesarea", "pontus", "hugh", "lincoln",
        "thuringia", "landgraves", "trinitarians", "valois", "cecilia", "clement",
        "felicity", "chrysogonus", "catherine", "sina", "silvester", "silvestrine",
        "alexandria", "friars", "carmelite", "carmelites", "sergius", "bacchus",
        "marcellus", "apuleius", "beverley", "titus", "juda", "reuben", "gad", "aser",
        "nephthali", "manasses", "levi", "issachar", "zabulon", "joseph", "benjamin",
        "milan", "paris", "poland", "england", "westminster", "vatican", "franciscans",
        "franciscan", "washbourne", "bwb", "cwq", "foster", "mark", "edward", "martin",
        "amavit", "pretiosa", "exultabunt", "justorum", "confundatur", "confundantur",
        "vindica", "afferentur", "loquebar", "dilexisti", "cognovi", "terribilis",
        "coagitatam", "bvm",
    }
)

SUMMER_ERRATA_TEXT = """
# ---- DR Reading adjustments (verified against cached Tesseract 5 .txt + IIIF JPEGs) ----
[sancti.07_02_visitation_bvm.lesson]
The voice of my beloved, behold he cometh => BEHOLD, he cometh,
the hills. => the hills:
our wall, => our wall:
looking through the lattices. => peering through the lattices.
For winter is now past, => For now is winter past,
rain is => rain is
is come: => is come;
her green figs: => her green figs,
thy face => thy face

[sancti.07_02_visitation_bvm.gospel]
And Mary rising up in those days, => AT that time, Mary rising up,
haste into => haste, into
Zachary, => Zacharias,
salutation of Mary, => salutation of Mary,
voice of thy salutation => voice of thy greeting
unto me? => to me?
my ears, => mine ears,
my Saviour. => my Saviour.

[sancti.07_02_visitation_bvm.gospel_nativity]
The book of the generation => THE Book of the Generation
Abraham: => Abraham.
And Manesses begot => And Manasses begot
And after => And, after
the son of Abraham. => the son of Abraham.

[sancti.07_05_st_antony_mary_zaccaria.epistle]
For bodily exercise is profitable to little: but godliness => GODLINESS
to all things, => unto all things,
therefore => hereunto
we labor => we labour
word, in => word, in
Till I come, => Until I come,
by prophesy, => by prophecy,
imposition of => laying on of
to all. => unto all.
to thyself and to doctrine: => to thyself, and unto doctrine:
to thyself, and to doctrine: => to thyself, and unto doctrine:
both save thyself => save both thyself

[sancti.07_05_st_antony_mary_zaccaria.gospel]
Amen I say to you, => AT that time: Jesus said to His disciples,
enter into it. And embracing them, and laying his hands upon them, he blessed them. And when he was gone => enter into it. And when He was gone
running up and kneeling => running up and kneeling
Jesus said to him, Why => Jesus said unto him, Why
said to him: => said unto him,
Why callest thou me good? => Why callest thou me good?
None is good but one, => None is good save one,
But one is good, => None is good save one,
do no fraud, => defraud not,
said to him: => said unto him,
all these have I observed from my youth. => all these things have I observed from my youth.
looked on him, => looking upon him,
looking on him, => looking upon him,
said to him: => said unto him,
wanting to thee: go, => wanting unto thee: go,
give to the poor, => give unto the poor,

[sancti.07_06_octave_day_of_sts_peter_and_paul.gospel]
And forthwith Jesus obliged his disciples to go up into the boat, => AT that time: Jesus constrained His disciples to go up into the boat,
people. => multitudes.
people, => multitude,
seeing him walk => seeing Him walking
fear ye not. => be not afraid.
Indeed thou art => Truly, Thou art

[sancti.07_10_seven_brothers.gospel]
As he was yet speaking => AT that time: as Jesus was speaking
and his brethren => and brethren

[sancti.07_12_st_john_gualbert.gospel]
You have heard => AT that time: Jesus said to His disciples, Ye have heard
neighbor, => neighbour,
thy enemy. => thine enemy.
say to you, => say unto you,
do good to them => do good unto them
That you may be => that ye may be
good, and bad, => good and the bad,
may be => may be
if you love => if ye love
shall you have? => shall ye have?
do you more? => do ye more?
do not also => do not also
shall ye have? => shall ye have?
if you salute => if ye salute
heathens this? => heathen this?
Be you therefore => Be ye therefore

[sancti.07_16_our_lady_of_mount_carmel.lesson]
As the vine I have brought forth a pleasant odour: => AS the vine brought I forth a pleasant savour,
over to me, => over unto me,
my generations. => everlasting generations.
hearkeneth to me, => hearkeneth unto me,

[sancti.07_17_st_alexius.epistle]
But godliness => DEARLY beloved: Godliness
whereunto thou art called, and hast confessed a good confession before many witnesses. =>
eternal life,. => eternal life.

[sancti.07_20_st_jerome_emiliani.gospel]
Then were little children presented to him, that he should impose hands upon them => AT that time: There were little children presented to Jesus, that He should put His hands on them
said to them: => said unto them,
come to me: => come unto me:
for the kingdom of heaven is of such. => for of such is the Kingdom of Heaven.
for such => of such
imposed hands upon them, => laid His hands on them,
said to him: => said unto him,
who said to him: => Who said unto him,
Why asketh thou me => Why askest thou me
He said unto him, Which? => He saith to Him, Which?
saith to him: => saith to Him,
neighbor => neighbour
All these I have kept => All these have I kept
said to him: => saith unto him,
give to the poor, => give it to the poor,

[sancti.07_22_st_mary_magdalen.lesson]
I will rise, and will go about => I WILL rise, and go about
I will seek him => will I seek him
I sought him, and I found him not. => I have sought, and have not found him.
Have you seen => Have ye seen
When I had a little => When I had a little
and I will not let him go, => and will not let him go,
till I bring him => until I bring him
roes and the harts => roes and harts
you stir not up, => ye stir not up,
nor awake my beloved, => nor wake my beloved
till she please. => until she please.
thy arm, => thine arm;
fire and flames. => lamps of fire and flames.
neither can the floods => nor shall the floods
should give all => have given all

[sancti.07_22_st_mary_magdalen.gospel]
And one of the Pharisees desired him to eat => AT that time: One of the Pharisees desired Jesus that He would eat
the one who owed => the one owed
say to thee. => say to thee.
Dost thou see this woman? => Seest thou this woman?
I say to thee: => I say unto thee:
to thee, Many => unto thee, Many
made thee safe; => saved thee;
made thee safe, => saved thee;

[sancti.07_23_st_apollinaris.epistle]
The ancients therefore that are among you, I beseech, who am myself also an ancient, => DEARLY beloved: The Elders that are among you, I beseech you, I who am myself also an Elder
you shall receive => ye shall receive
ye young men, => ye young men,
do you all => do ye all
Be you humbled => Be ye humbled
ancients. => Elders.
called us into his => called us unto His
befalls => befals
you have suffered => ye have suffered

[sancti.07_23_st_apollinaris.gospel]
And there was also a strife amongst them, => AT that time: There was a strife among the disciples,
But you not so: => But not so ye:
not so you: => not so ye:
he that is the leader, as he that serveth. => he that is leader, as he that serveth.
Is it not he => Is not he
And you are they => And ye are they
I dispose to you, as my Father hath disposed to me, => I appoint to you, as my Father hath appointed unto me,
That you may eat => that ye may eat

[sancti.07_25_st_james.epistle]
For I think => BRETHREN: I think
us apostles, => us Apostles,
to death: => unto death:
because of Christ, => because of Christ,
you are wise => ye are wise
you are strong; => ye are strong;
you are noble, => ye are noble,
honourable, => noble,
without honour. => are ignoble.
Even until this hour => Even up to this hour
until this hour => up to this hour
are persecuted, => suffer persecution,
we suffer it. => we endure it:
suffer it: => endure it:
own hands: => hands:
as the refuse => as it were the refuse
even until now. I write not these things to confound you, => up to this time. Not to confound you do I write this;
dearest children. => most dear children.
if you have => if ye have
by the gospel, I have => by the Gospel have I

[sancti.07_25_st_james.gospel]
Then came to him the mother => AT that time, The mother
The mother of the sons of Zebedee with her sons, => The mother of the sons of Zebedee came unto Jesus with her sons,
adoring => worshipping
You know not what you ask. => Ye know not what ye ask.
you know not => Ye know not
Can you drink => Can ye drink
you shall drink; => ye shall drink;
you shall drink: => ye shall drink;
right or left hand, => right hand or on my left,
give to you, => give unto you,

[sancti.08_02_st_alphonsus_liguori.epistle]
Thou therefore, my son, be strong => DEARLY beloved: Be strong
by many witnesses, => before many witnesses,
secular businesses; => worldly business:
in all things understanding. => understanding in all things.

[sancti.08_02_st_stephen_i.lesson]
And sending from Miletus => IN those days: Paul sending from Miletus
the ancients of => the Elders of
You know => Ye know
you know => Ye know
befell => befel

[sancti.08_06_transfiguration.epistle]
For we have not by following artificial fables, made known to you => DEARLY beloved, We have not followed cunningly-devised fables, when we made known to you
we were eyewitnesses of his greatness. => have been made eye-witnesses of His Majesty.
coming down to him => coming down to Him
you do well => ye do well

[sancti.08_08_sts_cyriacus_largus_smaragdus.epistle]
Therefore, we also give thanks to God => BRETHREN: We give thanks unto God
when you had => when ye had
you received it not => ye received it not
you, brethren, => ye, brethren,
you also => ye also
coutrymen => countrymen
to speak => to speak

[sancti.08_10_st_lawrence.epistle]
Now this I say: He who soweth sparingly, shall also reap sparingly: => BRETHREN: He that soweth sparingly, shall reap also sparingly:
shall also reap blessings. => shall reap also of blessings.
who soweth => that soweth
to every => unto every
dispersed abroad, => dispersed,
remaineth for ever. => endureth for ever.

[sancti.08_10_st_lawrence.gospel]
Amen, amen I say to you, => AT that time, Jesus said to His disciples: Amen, amen I say unto you,
die, Itself remaineth => die, itself remaineth
life eternal. => life everlasting.
minister to me, let => minister unto me, let

[sancti.08_15_assumption_bvm.lesson]
And by my power I have trodden under my feet the hearts of all the high and low: and in all these I sought rest, => IN all things I sought rest,
to me: => unto me:
my elect. => mine elect.
mine elect. => mine elect.
and my power was in Jerusalem. => and in Jerusalem is my power.
my God his => my God is the
full assembly of saints => fulness of the Saints
portion of my God is the inheritance, and my abode is in the fulness of the Saints. => portion of my God is the inheritance thereof, and in the fulness of the Saints my abode.
I was exalted like a cedar in Libanus, => Like a cedar in Libanus was I exalted,
and as a cypress tree => and like a cypress-tree
I was exalted like a palm tree in Cades, => Like a palm-tree in Cades was I exalted,
and as a rose plant => and like a rose-plant
as a fair olive tree => like a fair olive-tree
As a fair olive tree => Like a fair olive-tree
and as a plane tree => and like a plane-tree
cinnamon. and aromatical balm => cinnamon and aromatic balm
I gave a sweet smell like cinnamon and aromatic balm: => Like cinnamon and aromatic balm I gave a sweet smell;
I yielded a sweet odour like the best myrrh: => like choice myrrh I yielded the sweetness of a perfume.

[sancti.08_15_assumption_bvm.gospel]
Now it came to pass as they went, that he entered => AT that time: Jesus entered
said to her, => said unto her,
careful, => solicitous,
But one thing => Now, one thing

[sancti.08_24_st_bartholomew.epistle]
Now you are => BRETHREN: Ye are
graces of healing, => graces of healings,
But be zealous => But be ye zealous
And I shew unto you yet a more excellent way. =>

[sancti.08_24_st_bartholomew.gospel]
And it came to pass in those days, that he went => AT that time: Jesus went
a plain place, => a plain place,

[sancti.08_29_beheading_of_st_john_the_baptist.lesson]
Thou therefore gird up thy loins, => IN those days: The word of the Lord came to me saying, Gird up thy loins,
to them all => to Juda all
to deliver thee. => to deliver thee.

[sancti.08_29_beheading_of_st_john_the_baptist.gospel]
For Herod himself had sent => AT that time: Herod sent
I will that forthwith => I wish that forthwith
was struck sad. => was saddened:
struck sad: => saddened:

# ---- September DR Reading adjustments (verified against cached Tesseract 5 .txt + IIIF JPEGs) ----
[sancti.09_14_exaltation_of_holy_cross.gospel]
Now is the judgment => AT that time: Jesus said to the multitudes of the Jews, Now is the judgment
all things to myself. => all things unto myself:
signifying what death he => signifying by what death He
answered him: We have heard out of the law, => answered Him, We have heard out of the Law,
how sayest thou: The Son of man => how sayest thou, The Son of Man
Who is this Son of man? => Who is this Son of Man?
said to them: Yet => said to them, Yet
whilst you have => whilst ye have
Whilst you have => Whilst ye have
that you may be => that ye may be
These things Jesus spoke; and he went away, and hid himself from them. =>

[sancti.09_15_seven_sorrows_bvm.lesson]
And they all adored the Lord, and said to her: The Lord => THE Lord
And Ozias the prince of the people of Israel, said to her: Blessed => Blessed
who hath directed thee to the cutting off the head of the prince of our enemies. Because => because
for that thou hast not spared thy life, => for whom thou hast not spared thy life

[sancti.09_15_seven_sorrows_bvm.gospel]
Now there stood by the cross of Jesus, his mother, and his mother’s sister, => AT that time: There stood by the Cross of Jesus, His Mother, and His Mother's sister
Mary Magdalen. => Mary Magdalene.
After that, he saith => After that He saith

[sancti.09_20_sts_eustace_and_companions.gospel]
And after these things he went forth, and saw a publican named Levi, => AT that time: Jesus saw a publican named Levi
receipt of custom, => Receipt of Custom;
But the Pharisees and scribes murmured, => And their Pharisees and Scribes murmured,
Why do you eat => Why do ye eat

[sancti.09_21_st_matthew.gospel]
And when Jesus passed on from hence, he saw a man sitting in the custom house, named Matthew; and he saith to him: => AT that time: Jesus saw a man sitting in the custom-house, named Matthew. And He saith to him,
But Jesus hearing it, said: => But Jesus hearing it, said,
Go then and learn what this meaneth, I will have mercy and not sacrifice. => Go, then, and learn what this meaneth, 'I will have mercy, and not sacrifice.'
just, but sinners. => just, but the sinners.

[sancti.09_29_st_michael.lesson]
The Revelation of Jesus Christ, which God gave unto him, to make known to his servants the things which must shortly come to pass: and signified, sending by his angel => IN those days: God signified the things which must shortly come to pass, sending by His Angel
and washed us from our sins in his own blood, => and hath washed us from our sins in His own Blood.

[sancti.09_29_st_michael.gospel]
At that hour the disciples came to Jesus, saying: => AT that time: The disciples came to Jesus, saying,
unless you be converted, => unless ye be converted,
children, you shall not enter => children, ye shall not enter
scandalize => scandalise
millstone => mill-stone
woe to that man => woe unto that man
And if thy eye => And if thine eye
See that you despise not => Take heed that ye despise not
I say to you, => I say unto you,

# ---- October DR Reading adjustments (verified against cached Tesseract 5 .txt + IIIF JPEGs) ----
[sancti.10_02_guardian_angels.lesson]
Behold I will send my angel, => THUS saith the Lord God: Behold, I will send mine Angel,
thy journey, => thy way,
Take notice of him, => Take heed of him,
do not think him one => think him not one
contemned: => contemned;
hast sinned, => shalt have sinned,
my name => my Name
to thy enemies, => unto thine enemies,
and will afflict => and afflict
thee. And my angel => thee; and mine Angel
, and shall bring thee in unto the Amorrhite, and the Hethite, and the Pherezite, and the Chanaanite, and the Hevite, and the Jebusite, whom I will destroy. => .

[sancti.10_04_st_francis_of_assisi.epistle]
But God forbid => BRETHREN: God forbid
the cross => the Cross
Christ; by whom => Christ, by Whom
to me, and I to the world. => unto me, and I unto the world.
any thing, => any thing,
And whosoever shall follow => And as many as shall follow
on them, => upon them,
troublesome to me; for I bear the marks of the Lord Jesus in my body. => troublesome to me: for I bear in my body the marks of the Lord Jesus.
brethren. Amen. => Brethren. Amen.

[sancti.10_07_most_holy_rosary.lesson]
The Lord possessed me => THE Lord possessed me
in the beginning of his ways, before he made any thing from the beginning. => from the beginning of His ways, before He made any thing, from the beginning.
I was set up from eternity, and of old before the earth was made. => From eternity was I established, and of old, before the earth was made.
already conceived. neither had the fountains of waters as yet sprung out: => already conceived.
Now therefore, ye children, hear me: => Now, therefore, O children, hearken unto me,
Hear instruction and be wise, => Hear ye instruction, and be ye wise,
shall have salvation from the Lord: => shall draw salvation from the Lord.

[sancti.10_09_sts_denis_and_companions.lesson]
But Paul standing in the midst of the Areopagus, said: => IN those days: Paul standing in the midst of the Areopagus, said,
you are too superstitious. => ye are too superstitious.
written: To the unknown God. => written, To the unknown God.
you worship, without knowing it, that I preach to you: => ye worship without knowing it, that I preach to you.
who made the world, and all things therein; he, being => Who made the world and all things therein, seeing He is
hands; Neither is he => hands, neither is He
men’s hands, => men's hands,
thing; seeing it is he who => thing, seeing it is He Who
as though he needed => as though He needed
things: And hath made of one, all mankind, => things; and hath made out of one, all mankind,
habitation. That => habitation: that
happily => haply
after him or find him, although he => after Him, or find Him, although He
us: For in him we live, and move, and are; => us. For in Him we live, and move, and are:
poets said: For we are also his offspring. => poets have said, For we are also His offspring.
the divinity => the Godhead
gold, or silver, => gold or silver,
art, and device => art and the device
every where => everywhere
penance. Because he => penance, because He
he will judge => He will judge
man whom he hath appointed; => Man Whom He hath appointed,
raising him up => raising Him up
resurrection of the dead, => Resurrection of the Dead,
others said: => others said,
believe; among whom was also Dionysius, the Areopagite, => believe: among whom was also Dionysius the Areopagite,

[sancti.10_18_st_luke.epistle]
And thanks be to God, who => BRETHREN: I give thanks unto God, Who
exhortation; but => exhortation: but
gospel => Gospel
churches. And => Churches: and
churches => Churches
administered by us, to => administered by us to
determined will: Avoiding => determined will: avoiding
things; but => things: but
you, Either => you: either
fellow labourer => fellow-labourer
you, or => you: or
apostles of the Churches, => Apostles of the Churches,

[sancti.10_20_st_john_cantius.epistle]
mercy. And mercy => mercy: but mercy
without mercy to him => without mercy unto him
food: And one => food, and one
them: Go => them, Go
filled; yet => filled: yet
body, what => body: what

[sancti.10_23_most_holy_redeemer.epistle]
Blessed be => BLESSED be
who hath => Who hath
places, in Christ: As he chose us in him => places in Christ: as He chose us in Him
his sight => His sight
children through Jesus Christ unto himself: => children, through Jesus Christ unto Himself,
his will: Unto => His will, unto
his grace, in which he hath graced us in his beloved son. => His grace, in which He hath graced us in His beloved Son.
In whom we have redemption through his blood, => In Whom we have redemption through His Blood,
his grace, Which hath => His grace, which hath
prudence, That he => prudence: that He
his will, according to his good pleasure, which he hath purposed in him, => His will, according to His good pleasure, which He hath purposed in Him.

[sancti.10_23_most_holy_redeemer.gospel]
And no man => AT that time: Jesus said to Nicodemus, No man
he that descended => He that descended
Son of man who => Son of Man, Who
Son of man be => Son of Man be
in him, may not perish; but may have life everlasting. => in Him may not perish, but have life everlasting.
For God sent not his Son into the world, to judge => For God sent not His Son into the world to judge
saved by him. => saved by Him.
He that believeth in him => He that believeth in Him
judged. But he that doth not believe, is already judged: => judged: but he that believeth not, is judged already:
in the name => in the Name
only begotten => only-begotten

[sancti.10_24_st_raphael.lesson]
For it is good => IN those days: The Angel Raphael said to Tobias, It is good
a king: but => a king, but
everlasting. But => everlasting. But
soul. I discover then => soul. I discover, then,
and hide the dead by day in thy house, and bury them by night, => and by day didst hide the dead in thy house, and by night bury them,
to the Lord. => unto the Lord.
son’s wife => son's wife
angel Raphael, => Angel Raphael,
seven, who stand => seven that stand

[sancti.10_28_sts_simon_and_jude.gospel]
These things I command you, that you love one another. => AT that time; Jesus said to His disciples, These things I command you, that ye love one another.
you, know ye, that => you, know ye that
If you had been => If ye had been
own: but because you are not => own; but because ye are not
said to you: => said to you,
persecute you: if => persecute you: if
do to you for my name’s sake: => do unto you, for my Name's sake,
him who sent me. => Him that sent me.
sin; but => sin; but
law: They hated me without cause. => Law, They hated me without a cause.

[sancti.10_31_vigil_of_all_saints.lesson]
And I saw: and behold => IN those days: Behold, I, John, saw
throne and of the four living creatures, and in the midst of the ancients, => Throne and of the four Living Creatures, and in the midst of the Elders,
he came => He came
him that sat on the throne. => Him that sat on the Throne.
he had opened => He had opened
living creatures, and the four and twenty ancients => Living Creatures, and the four-and-twenty Elders
prayers of saints: And they sung a new canticle, saying: Thou art worthy, => prayers of the Saints: and they sung a new song, saying, Worthy art Thou,
thereof; because thou wast => thereof: because Thou wast
to God, in thy blood, => unto God, in Thy blood,
nation. And hast made us to our God a kingdom and priests, => nation: and hast made us to our God a kingdom and priests:
many angels => many Angels
throne, and the living creatures, and the ancients; => Throne, and the Living Creatures, and the Elders:
thousands, Saying with a loud voice: The Lamb that was slain is worthy to receive => thousands: saying, with a loud voice, Worthy is the Lamb that was slain to receive
divinity, => godhead,
benediction. => blessing: world without end. Amen.

# ---- November DR Reading adjustments (verified against cached Tesseract 5 .txt + IIIF JPEGs) ----
[sancti.11_01_all_saints.lesson]
And I saw another angel => IN those days: Behold, I, John, saw another Angel
living God; and he => Living God. And He
angels, => Angels
sea, Saying: => sea: saying,
signed, an hundred forty-four thousand => signed: an hundred and forty-and-four thousand
Juda, were => Juda were
signed: Of the tribe of Ruben, twelve thousand signed: => signed: of the tribe of Reuben, twelve thousand signed:
signed: Of the tribe of => signed: of the tribe of
multitude, which => multitude which
throne, => Throne,
hands: And => hands; and
saying: Salvation => saying, Salvation
God, who sitteth => God Who sitteth
angels => Angels
Throne, and the ancients, and the four living creatures; => Throne, and the Elders, and the four Living Creatures;
Saying: Amen. Benediction, => saying, Amen. Blessing,

[sancti.11_01_all_saints.gospel]
And seeing the multitudes, he => AT that time: Jesus seeing the multitudes,
mountain, and when he => mountain; and when He
his disciples came unto him. And opening his mouth, he taught them, saying: => His disciples came unto Him. And opening His mouth, He taught them, saying,
spirit: for => spirit; for
kingdom of heaven. => Kingdom of Heaven.
meek: for => meek; for
mourn: for => mourn; for
justice: for they shall have their fill. => justice; for they shall be filled.
merciful: for => merciful; for
heart: for => heart; for
peacemakers: for they shall be called children of God. => peace-makers; for they shall be called the children of God.
persecution for justice’ sake: for => persecution for justice's sake; for
against you, untruly, for my sake: Be glad => against you untruly, for my sake: be glad
in heaven. For so they persecuted the prophets that were before you. => in heaven.

[sancti.11_11_st_martin_of_tours.gospel]
No man lighteth a candle, => AT that time: Jesus said to His disciples: No man lighteth a candle,
bushel; but => bushel, but
candlestick, that they that come in, => candlestick: that they that come in
thy eye. If thy eye => thine eye. If thine eye
lightsome: but => lightsome: but
Take heed therefore, => Take thou heed, therefore,
darkness; the whole shall be lightsome; and as a bright lamp, => darkness, the whole shall be lightsome, and as a bright lamp
"""

SUMMER_MANUAL_MASSES_TEXT = r"""
[sancti.07_01_most_precious_blood]
introit | chant | THOU hast redeemed us, O Lord, in Thy Blood, out of every tribe, and tongue, and people, and nation : and hast made us unto our God a Kingdom. Ps. The mercies of the Lord I will sing for ever : unto generation and generation will I show forth Thy truth with my mouth. | REDEMISTI nos, Domine, in sanguine tuo, ex omni tribu, et lingua, et populo, et natione, et fecisti nos Deo nostro regnum. Ps. Misericordias Domini in aeternum cantabo : in generationem et generationem annuntiabo veritatem tuam in ore meo.
collect | text | ALMIGHTY and everlasting God, Who didst appoint Thine only-begotten Son the Redeemer of the world, and wert pleased to be reconciled to us by His Blood : grant, we beseech Thee, that in this solemn worship, we may so truly venerate the Price of our redemption, and by Its power be so effectually protected from the evils of this earthly life, as to enjoy the fruit thereof for ever in heaven. Through the same our Lord, &c. |  | Commem. of St. John's Octave-day, p. 456; with corresponding Secret and Post-Communion.
epistle | ref | Heb. 9: as on Passion Sunday, page 124.
gradual | chant | This is He that came by Water and Blood, Jesus Christ: not by Water only, but by Water and Blood. Three there are that give testimony in heaven, the Father, the Word, and the Holy Ghost: and these three are one. And there are three that give testimony on earth: the Spirit, the Water, and the Blood; and these three are one, † Allel., allel. If we receive the testimony of men, the testimony of God is greater. Alleluia. | Hic est qui venit per aquam et sanguinem, Jesus Christus: non in aqua solum, sed in aqua et sanguine. Tres sunt qui testimonium dant in coelo, Pater, Verbum, et Spiritus Sanctus: et hi tres unum sunt. Et tres sunt qui testimonium dant in terra, Spiritus, aqua, et sanguis: et hi tres unum sunt. † Alleluia, alleluia. Si testimonium hominum accipimus, testimonium Dei majus est. Alleluia. | † On the Friday after the Fourth Sunday in Lent, the Gradual is said up to the † only, and then:
tract | chant | God hath graced us in His beloved Son: in Whom we have redemption through His Blood. The remission of sins, according to the riches of His grace, which hath superabounded in us. Being justified freely by His grace, through the redemption which is in Christ Jesus. Whom God hath set forth to be a propitiation through faith in His Blood. | Gratificavit nos Deo in dilecto Filio suo: in quo habemus redemptionem per Sanguinem ejus. Remissionem peccatorum, secundum divitias gratiae ejus, quae superabundavit in nobis. Justificati gratis per gratiam ipsius, per redemptionem, quae est in Christo Jesu. Quem proposuit Deus propitiationem per fidem in Sanguine ipsius.
gospel | ref | John 19. At that time: When Jesus had taken the vinegar, as at the 6th line of the Gospel on page 98, and thence to its end.
offertory | chant | The Chalice of benediction which we bless, is it not the communion of the Blood of Christ? And the Bread which we break, is it not the partaking of the Body of the Lord ? | Calix benedictionis, cui benedicimus, nonne communicatio Sanguinis Christi est? Et panis quem frangimus, nonne participatio Corporis Domini est ?
secret | text | WE pray that through these Divine Mysteries we may draw near unto Jesus, the Mediator of the New Testament: and renew upon Thine Altar, O Lord of Hosts, the sprinkling of that Blood, which speaketh better than the blood of Abel. Through the same &c. |  | Preface, No. 6, page 16.
communion | chant | Christ was offered once to exhaust the sins of many: the second time He shall appear without sin to them that expect Him, unto salvation. | Christus semel oblatus est ad multorum exhaurienda peccata: secundo sine peccato apparebit, expectantibus se, in salutem.
postcommunion | text | ADMITTED to Thy sacred Table, O Lord, we have with joy drawn water from the fountains of the Saviour : O may His Blood, we beseech Thee, become within us a fountain of water springing up into everlasting life : Who with Thee liveth &c.

[sancti.07_02_visitation_bvm]
mass_reference | ref | As the Masses of the Visitation and of the Nativity of the B.V.M. differ only in the Epistle and Gospel, and in the use of the word Visitation or Nativity in the Collect and Secret, the Mass which follows has been adapted to both festivals. |  | On the 2nd July a Commemoration is made, in private Masses, of Sts. Processus and Martinian, Martyrs: Collect &c. at the end of the Visitation Mass, page 469. On the 8th Sept., of St. Adrian, Martyr: Collect &c. from the Mass, In virtute, page 302.
introit | chant | HAIL, holy Parent, who didst bring forth the King, Who ruleth heaven and earth for ever and ever. Ps. My heart hath uttered a good word: I speak of my works to the King. | SALVE, sancta Parens, enixa puerpera Regem: qui coelum terramque regit in saecula saeculorum. Ps. Eructavit cor meum verbum bonum: dico ego opera mea Regi.
collect | text | UNTO Thy servants, we beseech Thee, O Lord, do Thou impart the gift of heavenly grace: that as the Childbirth of the blessed Virgin was unto them the beginning of salvation, so the prayerful solemnity of her Visitation (or Nativity) may give them an increase of peace. Through &c.
lesson | reading | dr:Song. 2:8-14 |  | On the Nativity, instead of the following Lesson, is said the Lesson, The Lord possessed me, page 384.
gradual | chant | Blessed and glorious art thou, O Virgin Mary: who without spot wert found the Mother of the Saviour. Virgin Mother of God, He Whom the whole world cannot take: enclosed Himself in thy womb, being made man. † Alleluia, allel. Happy art thou, O sacred Virgin Mary, and most worthy of all praise: because from thee arose the Sun of Justice, Christ our Lord. Alleluia. | Benedicta et venerabilis es, Virgo Maria: quae sine tactu pudoris, inventa es mater Salvatoris. Virgo Dei Genitrix, quem totus non capit orbis: in tua se clausit viscera factus homo. † Alleluia, alleluia. Felix es, sacra Virgo Maria, et omni laude dignissima: quia ex te ortus est sol justitiae, Christus Deus noster. Alleluia.
gospel | reading | dr:Luke. 1:39-47 |  | On the Nativity, instead of the following Gospel, is said the Gospel, Matt. 1, page 469.
offertory | chant | Blessed art thou, O Virgin Mary, that didst bear the Creator of all things: that didst bring forth Him who made thee, and for ever remainest a virgin. | Beata es, Virgo Maria, quae omnium portasti Creatorem; genuisti qui te fecit, et in aeternum permanes virgo.
secret | text | MAY the loving-kindness of Thine only-begotten Son come to our aid, O Lord: that He Who, when born of the Virgin, took not from, but consecrated, the purity of His Mother, may on this the festival of her Visitation (or Nativity), cleanse us from our offences, and so make our offering acceptable unto Thee: with Whom He, Jesus Christ our Lord, liveth and reigneth, in the unity of the Holy Ghost &c. |  | Preface of B.V.M., No. 10, p. 17.
communion | chant | Blessed is the womb of the Virgin Mary, that bore the Everlasting Father's Son. | Beata viscera Mariae Virginis, quae portaverunt Aeterni Patris Filium.
postcommunion | text | WE have partaken of the Sacraments which year by year on this festival are dedicated unto Thee, O Lord: grant, we beseech Thee, that they may obtain for us the remedies both of this, and of everlasting life. Through our Lord Jesus Christ Thy Son &c.
gospel_nativity | reading | dr:Matt. 1:1-16 |  | Gospel for the Nativity B.V.M.
commemoration_collect | text | O GOD, Who dost surround and protect us by the glorious confession of Thy holy Martyrs Processus and Martinian, grant us both to profit by their example, and to be gladdened by their intercession. Through &c. |  | Commemoration of Sts. Processus and Martinian, Martyrs (July 2).
commemoration_secret | text | RECEIVE, O Lord, these prayers and Gifts: and that they may be worthy of Thy regard, O let us be helped by the prayers of Thy Saints. Through &c.
commemoration_postcommunion | text | REFRESHED by communion with the sacred Body and precious Blood, we beseech Thee, O Lord our God, that the Mystery, which we have performed with a loving devotion, we may receive unto our sure redemption. Through the same &c. |  | When Mass is of these Saints, it is Sapientiam, page 312, excepting as follows: Prayers, as above; Epistle, Heb. 10, page 314; and Gospel, Matt. 16, page 302.

[sancti.07_03_octave_of_sts_peter_and_paul]
mass_reference | ref | Mass, when of the Octave of Sts. Peter and Paul on July 3 or 4, as follows.
introit | ref | Mihi autem, page 295. Collect, Secret, and P. Com., as on June 29, page 461. 2nd and 3rd Collects, see page 5 for 'Octaves,' with Corresponding Secrets and P. Coms.
lesson | ref | Acts 5, page 214, In those days, By the hands.
gradual | ref | Constitues, page 462, changing the V. at † to Rogavi.
gospel | ref | Matt. 19, page 338. Offert., No. 2, In omnem, page 297. |  | Preface, No. 11, page 18. Comm., Vos qui, page 298.

[sancti.07_05_st_antony_mary_zaccaria]
introit | chant | MY speech, and my preaching, were not in the persuasive words of human wisdom: but in the showing of the spirit and of power. Ps. I will praise Thee, O Lord, with my whole heart: in the council of the just, and in the congregation. | SERMO meus et praedicatio mea non in persuasibilibus humanae sapientiae verbis: sed in ostensione spiritus et virtutis. Ps. Confitebor tibi, Domine, in toto corde meo: in consilio justorum et congregatione.
collect | text | GRANT, we beseech Thee, O Lord God, that, in the spirit of Thine Apostle Paul, we may acquire the all-surpassing knowledge of Jesus Christ: wondrously versed in which knowledge, blessed Antony Mary gathered together new companies of clergy and of holy women in Thy Church. Through the same &c. |  | Commem. of the Octave of Sts. Peter and Paul, page 461.
epistle | reading | dr:1Tim. 4:8-16
gradual | chant | God is my witness how I long after you all in the tender mercies of Jesus Christ. And this I pray that your charity may more and more abound in knowledge, and in all understanding. That you may approve the better things: that you may be sincere and without offence unto the day of Christ. Allel., allel. Filled with the fruit of justice through Jesus Christ; unto the glory and praise of God. Alleluia. | Testis mihi est Deus quo modo cupiam omnes vos in visceribus Jesu Christi. Et hoc oro ut caritas vestra magis et magis abundet in scientia et in omni sensu. Ut probetis potiora: ut sitis sinceri et sine offensa in diem Christi. Allel., allel. Repleti fructu justitiae per Jesum Christum: in gloriam et laudem Dei. Alleluia.
gospel | reading | dr:Mark. 10:15-21
offertory | chant | In the sight of the Angels will I sing praise unto Thee: I will worship towards Thy holy temple, and give glory unto Thy Name. | In conspectu Angelorum psallam tibi: adorabo ad templum sanctum tuum et confitebor nomini tuo.
secret | text | VOUCHSAFE, O Lord, that unto the Table of this heavenly Banquet we may approach with a purity of mind and body such as marvellously adorned and shone forth in blessed Antony Mary when offering this most sacred Oblation. Through &c. |  | Preface, No. 11, p. 18.
communion | chant | Be ye followers of me, brethren: and mark them that so walk even as you have our model. | Imitatores mei estote, fratres: et observate eos qui ita ambulant, sicut habetis formam nostram.
postcommunion | text | MAY the Heavenly Banquet whereat we have been refreshed, O Lord Jesus Christ, inflame our hearts with a fire such as burned in blessed Antony Mary when he raised the Host of Salvation as a standard of victory against the foes of Thy Church. O Thou &c.

[sancti.07_06_octave_day_of_sts_peter_and_paul]
introit | ref | Sapientiam, page 312.
collect | text | O GOD, Whose right hand upheld blessed Peter as he sank when walking on the waves: and thrice from the depths of the sea delivered his fellow-apostle Paul when suffering shipwreck: do Thou graciously hear us, and grant, that through the merits of both, we may obtain the glory of everlasting life. O Thou that livest &c.
lesson | ref | No. 8, page 319, These are men of mercy; with the Gradual, No. 2, Justorum animae, the verse of which at † is altered to Vos estis.
gospel | reading | dr:Matt. 14:22-33
offertory | ref | No. 4, page 322, Exultabunt.
secret | text | WE offer Thee, O Lord, our prayers and Gifts: and that these may be worthy of Thy regard, grant that we may be helped by the prayers of Thine Apostles Peter and Paul. Through &c. Preface, No. 11, p. 18.
communion | ref | No. 5, page 323, Justorum.
postcommunion | text | DO Thou, O Lord, protect Thy people: and ever defend those who trust in the patronage of Thine Apostles Peter and Paul. Through &c.

[sancti.07_07_sts_cyril_and_methodius]
introit | ref | Sacerdotes tui, page 325.
collect | text | ALMIGHTY and everlasting God, Who by means of Thy blessed Confessors and Pontiffs Cyril and Methodius, wert pleased to bring the people of Slavonia to the acknowledgment of Thy Name: grant, that we who glorify Thee on this their festival, may come to be joined to their fellowship. Through &c.
epistle | ref | Heb. 7, with the Gradual, Sacerdotes ejus, page 326.
gospel | ref | Luke 10, page 297. Offert., No. 3, p. 322, Mirabilis Deus.
secret | text | REGARD, we beseech Thee, O Lord, both our prayers and the Offerings of Thy faithful people: that they may be agreeable unto Thee on this festival of Thy Saints, and confer upon us the help of Thy propitiation. Through &c.
communion | ref | No. 7, page 323, Quod dico.
postcommunion | text | WE, upon whom Thou vouchsafest to bestow these Gifts of Heaven, beseech Thee, Almighty God, to give us also, by the intercession of Thy Saints, Cyril and Methodius, the strength to despise the things of earth. Through &c.

[sancti.07_08_st_elizabeth_of_portugal]
mass_reference | ref | Mass, Cognovi, page 348, the Collect excepted.
collect | text | O MOST merciful God, Who, among other rare gifts, didst adorn the blessed Queen Elizabeth with the grace of allaying the furies of war: do Thou, through her intercession, grant that, after enjoying in this mortal life that peace for which we humbly beg, we may attain unto the joys that never end. Through &c.

[sancti.07_10_seven_brothers]
introit | ref | Laudate, No. 4, page 316.
collect | text | GRANT, we beseech Thee, Almighty God, that we who know these glorious Martyrs to have been valiant in the confession of Thy faith, may now feel them compassionate in interceding for us with Thee. Through &c.
lesson | ref | Who shall find a valiant woman, page 348.
gradual | ref | Anima nostra, page 312, changing the V. at † to Haec est vera.
gospel | reading | dr:Matt. 12:46-50
offertory | ref | No. 1, page 322, Anima nostra.
secret | text | LOOK down, we beseech Thee, O Lord, and be appeased by this Sacrifice; that by the intercession of Thy holy Martyrs, it may profit us both unto devotion and salvation. Through &c.
communion | ref | No. 3, page 322, Quicumque.
postcommunion | text | GRANT, we beseech Thee, Almighty God, that, by the intercession of these Thy Saints, we may obtain the effect of that salvation, of which, in these Mysteries, we have received the pledge. Through &c.

[sancti.07_11_st_pius_i]
mass_reference | ref | Mass, Statuit, p. 298.

[sancti.07_12_st_john_gualbert]
mass_reference | ref | Mass, Os justi, page 337, the Gospel excepted. For Commemoration of Sts. Nabor and Felix, see below.
gospel | reading | dr:Matt. 5:43-48
commemoration_collect | text | GRANT, we beseech Thee, O Lord, that even as we fail not to celebrate the heavenly birthday of Thy holy Martyrs Nabor and Felix, so we may be continually helped by their prayers. Through &c. |  | Sts. Nabor and Felix, Martyrs. Mass, Salus, page 313, the following Prayers excepted.
commemoration_secret | text | MAY the Gifts of Thy people, we beseech Thee, O Lord, be made pleasing through the prayers of Thy holy Martyrs Nabor and Felix: and by the merits of those in honour of whose triumph they are presented, be perfected into a worthy offering unto Thy Name. Through &c.
commemoration_postcommunion | text | ON the heavenly birthday of these Thy Saints, we beseech Thee, O Lord, that we, who are fed by Thy sacramental Gift, may enjoy for all eternity the good things which, by Thy grace, form our present comfort. Through &c.

[sancti.07_13_st_anacletus]
mass_reference | ref | Mass, Sacerdotes, p. 301 ; but the Gospel is Luke 14, p. 299.

[sancti.07_14_st_bonaventura]
mass_reference | ref | Mass, except Secret and P. Com., In medio, page 327 (Epistle, No. 3. Gradual, No. 1, the V. at † being changed to Juravit; Offert., Veritas mea, page 327).
secret | ref | May the yearly festival, and P. Com., O God the Rewarder, page 327.

[sancti.07_15_st_henry_ii]
mass_reference | ref | Mass, Os justi, page 331, the Collect excepted. |  | (In England, St. Swithin: see Appendix.)
collect | text | O GOD, Who on this day didst transfer blessed Henry Thy Confessor from the eminence of an earthly realm unto Thine everlasting Kingdom: we suppliantly beseech Thee that, even as by the abundance of Thy preventing grace, Thou didst enable him to overcome the enticements of this life, so Thou wouldest make us, after his example, to disregard the allurements of this world, and to come unto Thee with pure minds. Through &c.

[sancti.07_16_our_lady_of_mount_carmel]
introit | chant | LET us all rejoice in the Lord, whilst celebrating this festival in honour of blessed Mary the Virgin, on whose solemnity the Angels rejoice, and praise the Son of God. Ps. My heart hath uttered a good word: I speak of my works to the King. | GAUDEAMUS omnes in Domino, diem festum celebrantes sub honore beatae Mariae Virginis: de cujus solemnitate gaudent Angeli, et collaudant Filium Dei. Ps. Eructavit cor meum verbum bonum : dico ego opera mea Regi.
collect | text | O GOD, Who hast especially adorned the Carmelite Order with the title of the most blessed and ever-virgin Mary Thy Mother; mercifully grant, that we who this day with solemn worship celebrate her Commemoration may, by her protecting power, be found worthy to attain unto the everlasting joys. O Thou that livest &c.
lesson | reading | dr:Sir. 24:23-31
gradual | chant | Blessed and honourable art thou, O Virgin Mary, who without spot wert found the Mother of the Saviour. Virgin Mother of God, He whom the whole world cannot take, enclosed Himself in thy womb being made man. All., all. Through thee, O Mother of God, hath our lost life been given back to us: thou who didst receive thine offspring from heaven, and bring forth a Saviour to the world. All. | Benedicta et venerabilis es, Virgo Maria: quae sine tactu pudoris inventa es mater Salvatoris. Virgo Dei Genitrix, quem totus non capit orbis, in tua se clausit viscera factus homo. Alleluia, alleluia. Per te, Dei Genitrix, nobis est vita perdita data: quae de coelo suscepisti prolem, et mundo genuisti Salvatorem. Alleluia.
gospel | ref | Luke 11, page 292.
offertory | chant | Remember, O Virgin Mother, that thou speak good things for us in the sight of God, to turn away His anger from us. | Recordare Virgo Mater, in conspectu Dei ut loquaris pro nobis bona, et ut avertat indignationem suam a nobis.
secret | text | DO Thou, we beseech Thee, O Lord, sanctify our Offerings; and grant that by the most salutary intercession of blessed Mary, Mother of God, they may profit us unto salvation. Through &c. |  | Preface, No. 10, page 17.
communion | chant | O Queen high-exalted o'er the world, Mary ever-virgin, who didst bring forth Christ, the Lord and Saviour of all, do thou intercede for our peace and salvation. | Regina mundi dignissima, Maria virgo perpetua, intercede pro nostra pace et salute: quae genuisti Christum Dominum, Salvatorem omnium.
postcommunion | text | MAY the venerated intercession of Thy glorious and ever-virgin Mother Mary help us, we beseech Thee, O Lord: that she, who hath loaded us with such constant favours, may both guard us from all peril, and unite us in the love of her. O Thou that livest &c.

[sancti.07_17_st_alexius]
mass_reference | ref | Mass, Os justi, p. 331, the Epistle and Gospel excepted. |  | Collect authorized for 'Roman Clergy.'
gospel | ref | Matt. 19, page 338.
collect | text | O GOD, Who didst render blessed Alexius, Thy Confessor, admirable by reason of his contempt of the world: grant, we beseech Thee, that by the help of his intercession Thy faithful people may despise earthly things, and ever aspire after those of heaven. Through &c.
epistle | reading | dr:1Tim. 6:6-12

[sancti.07_18_st_camillus_de_lellis]
introit | chant | GREATER love than this hath no man, that a man lay down his life for his friends. Ps. Blessed is he that understandeth concerning the needy and the poor: the Lord will deliver him in the evil day. | MAJOREM hac dilectionem nemo habet, ut animam suam ponat quis pro amicis suis. Ps. Beatus qui intelligit super egenum et pauperem : in die mala liberabit eum Dominus.
collect | text | O GOD, Who for the succour of the souls of such as are struggling in their last agony, didst adorn blessed Camillus with a special prerogative of charity: do Thou, we beseech Thee, through his merits pour down upon us the spirit of Thy love: that, in the hour of our departure, we may deserve to vanquish the enemy and attain unto the heavenly crown. Through &c. |  | Commemoration of St. Symphorosa and her Seven Sons, Martyrs: Collect, Secret, and P. Com. from the Mass, Sapientiam, page 312 [at 'N. and N.' say Symphorosa and her Sons].
epistle | ref | Dearly beloved, wonder not, page 229.
gradual | ref | Os justi, page 335. Gospel, John 15, page 294. Offert., in virtute, page 336.
secret | text | MAY this spotless Sacrifice, in which we renew the work of that immense charity of our Lord Jesus Christ, be unto us through the intercession of Saint Camillus, a salutary remedy against all the infirmities of mind and body: and, in our last agony, our solace and protection. Through the same &c. |  | Commem., page 313.
communion | chant | I was sick, and ye visited me: Amen, amen I say unto you, as long as ye did it to one of these my least brethren, ye did it unto me. | Infirmus fui, et visitastis me: Amen, amen dico vobis, quamdiu fecistis uni ex his fratribus meis minimis, mihi fecistis.
postcommunion | text | GRANT, we beseech Thee, O Lord, by means of this heavenly Food, which we, celebrating the feast of blessed Camillus Thy Confessor, have received with pious devotion, that, at the hour of death, we may be refreshed by Thy Sacraments, and that freed from all sins, we may deserve to be taken up rejoicing into the bosom of Thy mercy. O Thou that livest &c. |  | Commem., page 313. The Mass of Sts. Symphorosa &c. is: Introit, No. 5, page 316. Collect, Secret, and P. Com., from the Mass, Sapientiam, page 312 [at 'N. and N.' say Symphorosa and her Sons]. Epistle, No. 1, page 316. Gradual, No. 1, page 319. Gospel, No. 4, page 321. Offert., No. 2, and Comm., No. 3, page 322.

[sancti.07_19_st_vincent_de_paul]
mass_reference | ref | Sisters of Charity, etc. (A special Mass, page 590.) Mass, Justus ut palma, page 335, the Collect and Gospel excepted.
collect | text | O GOD, Who unto blessed Vincent didst give an apostolic strength for the preaching of the Gospel to the poor, and the promoting of the high repute of the Ecclesiastical Order: grant graciously, that we, who venerate his pious merits, may also be instructed by the examples of his virtues. Through &c.
gospel | ref | At that time, The Lord appointed, page 297.

[sancti.07_20_st_jerome_emiliani]
introit | chant | MY heart is poured out upon the earth on account of the trampling down of the daughter of my people: when the child and the suckling fainted away in the streets of the city. Ps. Praise the Lord, ye children: praise ye the Name of the Lord. | EFFUSUM est in terra jecur meum super contritione filiae populi mei: cum deficeret parvulus et lactens in plateis oppidi. Ps. Laudate, pueri, Dominum: laudate nomen Domini.
collect | text | O GOD, the Father of mercies, do Thou, by the merits and intercession of blessed Jerome, whom it pleased Thee to make a helper and a father to orphans, grant that we may faithfully keep that spirit of adoption, by which we are, both in name and in reality, Thy sons. Through &c. |  | Commem. of St. Margaret, Virgin and Martyr, from the Mass, Me expectaverunt, page 341.
lesson | ref | Isaias 58, Deal thy bread, as from the point † in the Lesson, Thus saith the Lord, Loose the bonds, page 667.
gradual | chant | Let thy fountains flow out abroad: and in the streets divide thy waters. Acceptable is the man that sheweth mercy and lendeth, he shall order his words with judgment: because he shall not be moved for ever. Alleluia, alleluia. He hath dispersed, he hath given to the poor: his justice endureth for ever and ever. Alleluia. | Deriventur fontes tui foras, et in plateis aquas tuas divide. Jucundus homo qui miseretur et commodat, disponet sermones suos in judicio: quia in aeternum non commovebitur. Allel., allel. Dispersit, dedit pauperibus: justitia ejus manet in saeculum saeculi. Alleluia.
gospel | reading | dr:Matt. 19:13-21
offertory | chant | When thou didst pray with tears, and didst bury the dead, and leave thy dinner, and by day didst hide the dead in thy house, and by night bury them, I it was that offered thy prayer unto the Lord. | Quando orabas cum lacrymis et sepeliebas mortuos, et derelinquebas prandium tuum, et mortuos abscondebas per diem in domo tua, et nocte sepeliebas eos, ego obtuli orationem tuam Domino.
secret | text | MOST merciful God, Who having destroyed all that was of the old man in blessed Jerome, wert pleased to create in him a new man after Thyself: grant by his merits, that we, likewise renewed, may offer this Victim of propitiation as a savour most pleasing unto Thee. Through &c. |  | Commem., page 343.
communion | chant | Religion clean and undefiled before God and the Father, is this: To visit the fatherless and the widows in their tribulation, and to keep oneself unspotted from this world. | Religio munda et immaculata apud Deum et Patrem haec est: Visitare pupillos et viduas in tribulatione eorum, et immaculatum se custodire ab hoc saeculo.
postcommunion | text | REFRESHED with the Bread of Angels, we suppliantly beseech Thee, O Lord, that we, who year by year joyfully celebrate the memory of blessed Jerome Thy Confessor, may both follow his example, and be enabled to obtain a most abundant reward in Thy Kingdom. Through &c. Commem., page 343.

[sancti.07_21_st_praxedes]
mass_reference | ref | Loquebar, page 339. Collect, Secret, and P. Comm. from the Mass, Dilexisti, page 344. Epistle, 1 Cor. 7, page 346. Gradual, Dilexisti, page 339, with V. at † altered to Specie tua. Gospel, Matt. 13, p. 342. Offert., Diffusa, p. 343. Comm., Simile est, p. 347.

[sancti.07_22_st_mary_magdalen]
introit | ref | Me expectaverunt, page 341.
collect | text | WE beseech Thee, O Lord, that we may have the help of the intercession of blessed Mary Magdalen: she at whose prayer Thou didst raise up from below her brother Lazarus when he was already four days dead. O Thou that livest &c.
lesson | reading | dr:Song. 3:2-5; Song. 8:6-7
gradual | chant | Thou hast loved justice and hated iniquity. Therefore hath God, thy God, anointed thee with the oil of gladness. Allel., allel. Graces poured abroad in thy lips: therefore hath God blessed thee for ever. Alleluia. | Dilexisti justitiam, et odisti iniquitatem. Propterea unxit te Deus, Deus tuus, oleo laetitiae. Allel., alleluia. Diffusa est gratia in labiis tuis: propterea benedixit te Deus in aeternum. Alleluia.
gospel | reading | dr:Luke. 7:36-50
offertory | ref | Filiae regum, page 345.
secret | text | MAY our Gifts, we beseech Thee, O Lord, be rendered acceptable unto Thee by the glorious merits of blessed Mary Magdalen: she, whose tendered homage and offering were graciously accepted by Thine only-begotten Son: Who with Thee liveth &c.
communion | ref | Feci judicium, page 348.
postcommunion | text | WE, who have received that one salutary Remedy, Thy precious Body and Blood, beg, that by the prayers of blessed Mary Magdalen, we may be delivered from all evils. O Thou that livest &c.

[sancti.07_23_st_apollinaris]
introit | ref | Sacerdotes Dei, page 301.
collect | text | O GOD, the Rewarder of faithful souls, Who hast consecrated this day by the martyrdom of blessed Apollinaris Thy Priest: grant unto Thy servants, we beseech Thee, that we, who celebrate his venerated festival, may obtain pardon by his prayers. Through &c. |  | Commem. of St. Liborius, Bishop of Le Mans: Collect &c. from the Mass, Statuit, page 323.
epistle | reading | dr:1Pet. 5:1-11
gradual | ref | Inveni David, p. 299; changing the V. at † to Juravit.
gospel | reading | dr:Luke. 22:24-30
offertory | ref | Veritas mea, page 300.
secret | text | GRACIOUSLY look down, O Lord, upon these Gifts which, in remembrance of blessed Apollinaris Thy Priest and Martyr, we lay before Thee, and offer up for our offences. Through &c. Commem., page 325.
communion | ref | Domine quinque, page 300.
postcommunion | text | WE who have received Thy holy Mysteries, beseech Thee, O Lord, that the protection of blessed Apollinaris may continue to comfort us : since Thou ceasest not to regard with mercy those to whom Thou dost concede such a help. Through &c. Commem., page 325.

[sancti.07_24_vigil_of_st_james]
mass_reference | ref | Mass, Ego autem, p. 293. Commemoration of St. Christina, Virgin and Martyr, from the Mass, Me expectaverunt, page 341. |  | See Notes V., Cl. 4, p. xiii; VI., Cl. 2, p. xv; VIII., p. xvii.

[sancti.07_25_st_james]
introit | ref | Mihi autem, page 295.
collect | text | BE Thou unto Thy people, O Lord, their Sanctifier and Defender: that aided by the protection of Thine Apostle James, they may please Thee by their manner of life, and serve Thee with secure minds. Through &c. |  | In private Masses, a Commem. is made of St. Christopher, Martyr: Collect &c. from the Mass, In virtute, page 302.
epistle | reading | dr:1Cor. 4:9-15
gradual | ref | No. 1, Constitues eos, page 295, with the special 3rd verse.
gospel | reading | dr:Matt. 20:20-23
offertory | ref | No. 2, page 297, In omnem terram.
secret | text | MAY the hallowed martyrdom of the blessed Apostle James, we beseech Thee, O Lord, render Thy people's Offerings agreeable unto Thee: and may that which our own merits cannot make suitable, be rendered pleasing unto Thee through his prayers. Through &c. |  | (Commem., page 304.) Preface, No. 11, page 18.
communion | ref | Vos qui secuti, page 298.
postcommunion | text | HELP us, we beseech Thee, O Lord, at the intercession of blessed James Thine Apostle: on whose festival we have joyfully received Thy Sacraments. Through &c. (Commem., page 304.) The Mass for St. Christopher, Martyr, is In virtute, page 302.

[sancti.07_26_st_anne]
introit | chant | LET us all rejoice in the Lord, whilst celebrating this festival in honour of blessed Anne; on whose solemnity the Angels rejoice, and praise the Son of God. Ps. My heart hath uttered a good word: I speak of my works to the King. | GAUDEAMUS omnes in Domino, diem festum celebrantes sub honore beatae Annae: de cujus solemnitate gaudent Angeli, et collaudant Filium Dei. Ps. Eructavit cor meum verbum bonum: dico ego opera mea Regi.
collect | text | O GOD, Who wert pleased to bestow upon blessed Anne the grace whereby she attained to become the Mother of her who brought forth Thine only-begotten Son: mercifully grant that we who celebrate her solemnity may be aided by her patronage with Thee. Through the same &c.
lesson | ref | Prov. 31, Who shall find a valiant woman, page 348.
gradual | chant | Thou hast loved justice and hated iniquity. Therefore hath God, thy God, anointed thee with the oil of gladness. Allel., allel. Grace is poured out in thy lips: therefore hath God blessed thee for ever. Alleluia. | Dilexisti justitiam, et odisti iniquitatem. Propterea unxit te Deus, Deus tuus, oleo laetitiae. Alleluia, alleluia. Diffusa est gratia in labiis tuis: propterea benedixit te Deus in aeternum. Alleluia.
gospel | ref | Matt. 13, page 342. Offert., Filiae regum, page 345.
secret | text | LOOK propitiously upon this Sacrifice, we beseech Thee, O Lord, that by the intercession of blessed Anne, the Mother of her who brought forth Thy Son, our Lord Jesus Christ, it may be profitable alike unto our devotion and salvation. Through the same &c.
communion | chant | Grace is poured abroad in thy lips: therefore hath God blessed thee for ever, and for ages of ages. | Diffusa est gratia in labiis tuis, propterea benedixit te Deus in aeternum, et in saeculum saeculi.
postcommunion | text | WE, who have been nourished by the heavenly Sacraments, beseech Thee, O Lord our God, that by the intercession of blessed Anne, whom it pleased Thee to make the Mother of her who brought forth Thy Son, we may deserve to attain eternal salvation. Through the same &c.

[sancti.07_27_st_pantaleon]
mass_reference | ref | Mass, Laetabitur, page 304.

[sancti.07_28_sts_nazarius_celsus_victor_innocent]
mass_reference | ref | Mass, Intret, page 309; the Prayers and Lesson excepted.
collect | text | MAY the blessed Confession of Thy Saints Nazarius, Celsus, Victor and Innocent strengthen us, O Lord: and of Thy goodness obtain help to our frailty. Through &c.
lesson | ref | No. 2, page 317, God rendered.
secret | text | GRANT, we beseech Thee, Almighty God, that by means of these Gifts, which we present in honour of Thy Saints Nazarius, Celsus, Victor and Innocent, we may both please Thee by offering them, and ourselves be quickened by Thine acceptance of them. Through.
postcommunion | text | BE Thou appeased, O Lord, by the intercession of Thy Saints Nazarius, Celsus, Victor and Innocent: and grant, we beseech Thee, that what we here celebrate by a temporal service, we may receive for our eternal salvation. Through &c.

[sancti.07_29_st_martha]
mass_reference | ref | Mass, Dilexisti, page 344, the Gospel excepted, which is taken from the Assumption, p. 499. Commemoration of St. Felix &c., as under.
commemoration_collect | text | GRANT, we beseech Thee, O Lord, that even as now, in this passing life, Thy Christian people joyfully celebrate Thy Martyrs, Felix, Simplicius, Faustinus, and Beatrice: so they may rejoice everlastingly with them in heaven; and obtain the effect of that which they seek in this celebration. Through &c. |  | Sts. Felix II., Pope, Simplicius, Faustinus, and Beatrice, Martyrs. Mass, Sapientiam, page 312, the Prayers excepted.
commemoration_secret | text | WE lay these offerings before Thee, O Lord, in remembrance of Thy holy Martyrs Felix, Simplicius, Faustinus and Beatrice: and suppliantly entreat that they may obtain for us both pardon and salvation. Through &c.
commemoration_postcommunion | text | GRANT, we beseech Thee, Almighty God, that the solemnity of Thy holy Martyrs Felix, Simplicius, Faustinus and Beatrice, which we have celebrated with these heavenly Mysteries, may obtain for us the pardon of Thy propitiation. Through &c.

[sancti.07_30_sts_abdon_and_sennen]
introit | ref | Intret, page 309.
collect | text | O GOD, Who didst abundantly bestow upon Thy Saints Abdon and Sennen the gift of Thy grace, so that they should attain unto this glory: grant unto us Thy servants the pardon of our sins, that, by the interceding merits of Thy Saints, we may deserve to be delivered from all adversities. Through &c.
epistle | ref | Brethren, Let us exhibit ourselves &c., as at the 4th line of page 104, and thence to the end thereof.
gradual | ref | Gloriosus, page 310 ; changing the V. at † to Justorum.
gospel | ref | Matt. 5, page 543. Offert., No. 3, page 322, Mirabilis.
secret | text | WE beseech Thee, O Lord, that this Sacrifice, which we, calling to mind the heavenly birthday of Thy holy Martyrs, offer unto Thee, may both set us free from the bonds of our depraved nature, and obtain for us the gifts of Thy mercy. Through &c.
communion | ref | No. 6, page 323, Posuerunt.
postcommunion | text | GRANT, O Lord, by the working of this Mystery, both that we may be cleansed from our vices, and that, by the intercession of Thy holy Martyrs Abdon and Sennen, our rightful desires may be accomplished. Through &c.

[sancti.07_31_st_ignatius_of_loyola]
introit | chant | IN the Name of Jesus let every knee bow, of those in heaven, on earth, and under the earth: and let every tongue confess that the Lord Jesus Christ is in the glory of God the Father. Ps. All they that love Thy Name shall glory in Thee: for Thou wilt bless the just. | IN nomine Jesu omne genu flectatur, coelestium, terrestrium et infernorum: et omnis lingua confiteatur quia Dominus Jesus Christus in gloria est Dei Patris. Ps. Gloriabuntur in te, omnes qui diligunt nomen tuum: quoniam tu benedices justo. | In England, St. Germain: see Appendix, p. 613a.
collect | text | O GOD, Who for the greater spreading of the glory of Thy Name, didst, through blessed Ignatius, reinforce Thy Church militant with a new soldiery: grant that we, who are fighting on earth, may, by following his example, and obtaining his help, deserve to be crowned with him in heaven. Through &c.
epistle | ref | Dearly beloved, Be mindful, page 305.
gradual | ref | Justus ut palma, page 332. Gospel, Luke 10, page 297.
offertory | chant | My truth and my mercy are with him: and in my Name shall his horn be exalted. | Veritas mea et misericordia mea cum ipso: et in nomine meo exaltabitur cornu ejus.
secret | text | MAY the gracious prayers of blessed Ignatius, O Lord God, accompany our Oblation: that these most sacred Mysteries, in which Thou hast constituted the source of all holiness, may likewise sanctify us in truth. Through.
communion | chant | I am come to cast fire upon earth: and what will I, but that it be kindled? | Ignem veni mittere in terram : et quid volo, nisi ut accendatur?
postcommunion | text | GRANT, O Lord, that this Sacrifice of Praise, which with thanksgiving we have offered in honour of blessed Ignatius, may, by his intercession, lead us unto the everlasting praise of Thy Majesty. Through &c.

[sancti.08_01_st_peters_chains]
mass_reference | ref | Mass, the Prayers excepted, as on June 29, page 461. In the Gradual, the V., Tu es, at †, is changed to Solve. |  | A Commemoration is made of St. Paul and of the Holy Machabees, Martyrs. Of the Prayers here following, those numbered 1, are of St. Peter; 2, of St. Paul; 3, of the Holy Machabees.
collect | text | O GOD, Who didst set free blessed Peter the Apostle, and bid him depart unhurt: do Thou, we beseech Thee, set us free from the bonds of our sins, and graciously keep back from us all things harmful. Through &c.
commemoration_collect_02 | ref | O God, Who by the preaching, page 390.
commemoration_collect_03 | text | MAY this crowned Brotherhood of Thy Martyrs gladden us, O Lord: and both give our faith an increase of strength, and comfort us by a manifold intercession. Through &c.
secret | text | BY the intercession of blessed Peter Thine Apostle, may the Sacrifice we offer unto Thee, O Lord, ever both quicken and defend us. Through.
commemoration_secret_02 | ref | Sanctify, O Lord, page 464.
commemoration_secret_03 | text | GRANT us, O Lord, with devout minds to celebrate Thy Mysteries in honour of Thy holy Martyrs: and thereby obtain an increase both of protection and joy. Through &c.
postcommunion | text | FILLED with the participation of Thy sacred Body and precious Blood, we beseech Thee, O Lord our God, that what we perform with a pious devotion, we may receive with assured redemption. Through &c.
commemoration_postcommunion_02 | ref | We who have partaken, page 464.
commemoration_postcommunion_03 | text | GRANT, we beseech Thee, Almighty God, that by advancing in virtue we may imitate the faith of those whose memory we celebrate by this partaking of Thy Sacrament. Through &c. |  | When Mass is of the Holy Machabees, it is as on the feast of St. Symphorosa, July 18, page 477, excepting the Prayers as above: Offert., No. 4, and Comm., No. 1, both page 322.

[sancti.08_02_st_alphonsus_liguori]
introit | chant | THE Spirit of the Lord is upon me: wherefore He hath anointed me to preach the Gospel to the poor, He hath sent me to heal the contrite of heart. Ps. Attend, O my people, unto my law: incline your ear to the words of my mouth. | SPIRITUS Domini super me: propter quod unxit me, evangelizare pauperibus misit me, sanare contritos corde. Ps. Attendite, popule meus, legem meam: inclinate aurem vestram in verba oris mei.
collect | text | O GOD, Who, through the zeal for the salvation of souls, which burnt in blessed Alphonsus-Maria Thy Confessor and Pontiff, didst enrich Thy Church with a new offspring; grant, we beseech Thee, that, instructed by his wholesome precepts, and strengthened by his example, we may be able happily to come unto Thee. Through &c. |  | Commem. of St. Stephen I., Pope and Martyr, Collect, p. 301.
epistle | reading | dr:2Tim. 2:1-7
gradual | chant | I remembered Thy judgments of old, O Lord, and was comforted: a fainting hath taken hold of me because of the wicked that forsake Thy law. I have not hid Thy justice within my heart: I have declared Thy truth and Thy salvation. Allel., allel. He was divinely directed unto the repentance of the nation, and took away the abomination of wickedness: and he directed his heart towards the Lord, and in the days of sinners he strengthened godliness. Alleluia. | Memor fui judiciorum tuorum a saeculo, Domine, et consolatus sum: defectio tenuit me pro peccatoribus derelinquentibus legem tuam. Justitiam tuam non abscondi in corde meo: veritatem tuam et salutare tuum dixi. Alleluia, alleluia. Ipse est directus divinitus in poenitentiam gentis, et tulit abominationem impietatis: et gubernavit ad Dominum cor ipsius, et in diebus peccatorum corroboravit pietatem. Alleluia.
gospel | ref | At that time: The Lord appointed, page 297.
offertory | chant | Honour the Lord with thy substance, and give Him of the first of all thy fruits. Withhold not him from doing good who is able: if thou art able, do good thyself also. | Honora Dominum de tua substantia, et de primitiis omnium frugum tuarum da ei. Noli prohibere benefacere eum, qui potest: si vales et ipse benefac.
secret | text | DO Thou, O Lord Jesus Christ, for an odour of sweetness, burn our hearts in the heavenly fire of this Sacrifice : Thou Who didst grant unto blessed Alphonsus-Maria both to celebrate these Mysteries, and by means of them to offer himself a holy sacrifice unto Thee : Who livest and reignest &c. Commem., page 302.
communion | chant | A great priest, who in his life propped up the house, and in his days fortified the temple: as a bright fire, and frankincense burning in the fire. | Sacerdos magnus qui in vita sua suffulsit domum, et in diebus suis corroboravit templum : quasi ignis effulgens, et thus ardens in igne.
postcommunion | text | O GOD, Who didst make blessed Alphonsus-Maria, Thy Confessor and Pontiff, a faithful dispenser and preacher of this divine Mystery: through his merits and prayers, grant that Thy faithful people may both frequently receive It, and receiving It, praise It without end. Through &c. |  | Commem., page 302.

[sancti.08_02_st_stephen_i]
introit | chant | HER Priests I will clothe with salvation, and her Saints shall exult with great joy. Ps. O Lord, remember David: and all his meekness. | SACERDOTES ejus induam salutari, et Sancti ejus exultatione exultabunt. Ps. Memento, Domine, David: et omnis mansuetudinis ejus. | The rest, excepting the Epistle, Gradual and Comm., is taken from the Mass, Sacerdotes Dei, page 301.
lesson | reading | dr:Acts. 20:17-21
gradual | ref | Ecce sacerdos, p. 324.
communion | ref | Domine quinque, p. 300.

[sancti.08_03_finding_of_st_stephen]
mass_reference | ref | Mass as on Dec. 26, page 57, but without Commems.; and in the Collect substitute 'finding of his body' for 'his martyrdom.'

[sancti.08_04_st_dominic]
mass_reference | ref | (See also a special Mass in the Appendix.) Mass, Os justi, page 331, the Prayers and the Epistle excepted.
collect | text | O GOD, Who wert pleased to illumine Thy Church by the merits and teachings of blessed Dominic Thy Confessor : do Thou by his intercession grant, that she may never want for temporal help, and ever advance in spiritual progress. Through &c.
epistle | ref | No. 3, p. 328, Dearly beloved.
gradual | ref | In the Gradual, Justus ut palma, p. 332, the V. at † is changed to Justus germinabit.
secret | text | SANCTIFY, O Lord, the Offerings which we dedicate unto Thee: that by the merits of blessed Dominic Thy Confessor, they may be profitable to us as a remedy. Through &c. Comm., Fidelis servus, p. 333.
postcommunion | text | GRANT, we beseech Thee, Almighty God, that we who are pressed down by the weight of our sins, may find relief by the patronage of blessed Dominic Thy Confessor. Through &c.

[sancti.08_05_st_mary_of_the_snows]
mass_reference | ref | Mass, Salve, No. V., from Pentecost to Advent, page 290.

[sancti.08_06_transfiguration]
mass_reference | ref | This is the Titular feast of Churches dedicated to the 'Saviour'; e.g., of the Cathedral of Rome, 'St. Saviour,' now better known as St. John Lateran.
introit | chant | THY lightnings have shone upon the world: the earth shook and trembled. Ps. How lovely are Thy tabernacles, O Lord of Hosts! my soul longeth and fainteth for the courts of the Lord. | ILLUXERUNT coruscationes tuae orbi terrae: commota est et contremuit terra. Ps. Quam dilecta tabernacula tua, Domine virtutum! concupiscit et deficit anima mea in atria Domini.
collect | text | O GOD, Who in the glorious Transfiguration of Thine only-begotten Son, didst confirm the mysteries of the faith by the testimony of the fathers: and Who, in the voice that came from the bright cloud, didst in a wonderful manner fore-signify our Adoption as Sons : mercifully vouchsafe to make us the fellow-heirs of that King of Glory, and the sharers of His bliss. Through the same &c. |  | Commemoration of St. Xystus, Pope, and Sts. Felicissimus and Agapitus, all Martyrs, from the Mass, Sapientiam, page 312.
epistle | reading | dr:2Pet. 1:16-19
gradual | chant | Beautiful art Thou above the sons of men: grace is poured abroad in Thy lips. My heart hath uttered a good word: I speak of my works to the King. Allel., allel. He is the brightness of eternal light, a mirror without spot: and the image of His goodness. Alleluia. | Speciosus forma prae filiis hominum : diffusa est gratia in labiis tuis. Eructavit cor meum verbum bonum: dico ego opera mea Regi. Alleluia, alleluia. Candor est lucis aeternae, speculum sine macula, et imago bonitatis illius. Alleluia.
gospel | ref | At that time Jesus took Peter, page 116.
offertory | chant | Glory and wealth are in His house: and His justice endureth for ever and ever, alleluia. | Gloria et divitiae in domo ejus: et justitia ejus manet in saeculum saeculi: alleluia.
secret | text | SANCTIFY, we beseech Thee, O Lord, the Gifts which we offer on the occasion of the glorious Transfiguration of Thine only-begotten Son: and in the flood of the brightness of His shining, cleanse us from the stains of our sins. Through the same &c. |  | Commem., p. 313. Preface, No. 3, page 16.
communion | chant | The vision ye have seen, tell it to no man, until the Son of Man be risen from the dead. | Visionem quam vidistis, nemini dixeritis, donec a mortuis resurgat filius hominis.
postcommunion | text | GRANT, we beseech Thee, Almighty God, that by the understanding of a purified mind we may attain unto the most holy Mysteries of the Transfiguration of Thy Son, which we now celebrate with a solemn office. Through the same &c. Commem., page 313.

[sancti.08_07_st_cajetan]
mass_reference | ref | Mass, Os justi, page 331, the Prayers and the Gospel excepted.
collect | text | O GOD, Who unto blessed Cajetan Thy Confessor didst grant the grace to imitate the Apostles in his manner of life: vouchsafe, that by his intercession and example, we may ever trust in Thee, and desire only the things of heaven. Through &c. |  | For Commemoration of St. Donatus, see below.
gospel | ref | Matt. 6, as on 14th Sunday after Pentecost, page 255.
secret | ref | From the Mass, Justus ut palma, page 335.
postcommunion | ref | P. Com., from the same Mass, page 335.
commemoration_collect | text | O GOD, the glory of Thy Priests, grant us, we beseech Thee, to feel the help of blessed Donatus Thy Bishop and Martyr, whose festival we celebrate. Through &c. |  | St. Donatus, Bishop of Arezzo, Martyr. Mass, as for St. Apollinaris, July 23, p. 481, the Prayers excepted.
commemoration_secret | text | GRANT, we beseech Thee, O Lord, that by the intercession of blessed Donatus Thy Bishop and Martyr, whom for the praise of Thy Name we honour by dedicating unto Thee these Gifts, there may be given to us an increase of the fruit of a pious devotion. Through &c.
commemoration_postcommunion | text | ALMIGHTY and merciful God, Who makest us at once participants and the ministers of Thy Sacraments: grant, we beseech Thee, that by the intercession of blessed Donatus Thy Martyr and Pontiff, we may advance, both by fellowship in the same faith, and by a worthy service. Through &c.

[sancti.08_08_sts_cyriacus_largus_smaragdus]
introit | chant | FEAR the Lord, all ye His Saints; for there is no want unto them that fear Him: the rich have wanted and suffered hunger, but they that seek the Lord shall not be deprived of any good. Ps. I will bless the Lord at all times: His praise shall ever be in my mouth. | TIMETE Dominum omnes Sancti ejus, quoniam nihil deest timentibus eum : divites eguerunt et esurierunt, inquirentes autem Dominum non deficient omni bono. Ps. Benedicam Dominum in omni tempore ; semper laus ejus in ore meo.
collect | text | O GOD, Who year by year rejoicest us by the solemnity of Thy holy Martyrs Cyriacus, Largus and Smaragdus: mercifully grant, that we who honour their heavenly birthday, may also imitate the courage of their suffering. Through &c.
epistle | reading | dr:1Thess. 2:13-16
gradual | chant | Fear the Lord, all ye His Saints, for there is no want unto them that fear Him. And they that seek the Lord: shall not want for any good. Alleluia, alleluia. The just shall shine forth: and like sparks in the reeds, shall run to and fro for ever. Alleluia. | Timete Dominum omnes Sancti ejus: quoniam nihil deest timentibus eum. Inquirentes autem Dominum: non deficient omni bono. Alleluia, alleluia. Fulgebunt justi : et tamquam scintillae in arundineto discurrent in aeternum. Alleluia.
gospel | ref | Mark 16, page 331. Offert., No. 2, page 322, Laetamini.
secret | text | MAY our devotion be accepted in Thy sight, O Lord: and be made salutary to us by the supplication of the Saints, on whose solemnity it is offered. Through &c.
communion | chant | And these signs shall follow them that believe in me: they shall cast out devils: they shall lay their hands upon the sick and they shall recover. | Signa autem eos qui in me credunt haec sequentur: daemonia ejicient, super aegros manus imponent et bene habebunt.
postcommunion | text | REFRESHED by this participation in the sacred Gift, we beseech Thee, O Lord our God, that, by the intercession of Thy holy Martyrs Cyriacus, Largus, and Smaragdus, we may experience the effect of the worship which we perform. Through &c.

[sancti.08_09_vigil_of_st_lawrence]
introit | ref | Dispersit, page 500. |  | See Note V., cl. 4, p. xiii. (In England, St. Oswald, p. 613b.)
collect | text | GIVE ear, O Lord, unto our prayers: and by the intercession of blessed Laurence Thy Martyr, whose festival we approach, graciously impart to us Thine unceasing mercy. Through &c. |  | Commem. of St. Romanus, Martyr, from the Mass, Laetabitur, page 304; 3rd Collect, No. 3, page 6.
lesson | ref | Ecclus. 51, page 339. Gradual, Dispersit, page 500, but up to the † only. Gospel, Matt. 16, p. 302.
offertory | chant | My prayer is pure, and therefore I ask that a place be given to my voice in heaven: for my judge is there, and He that knoweth my conscience is on high: let my prayer ascend to the Lord.
secret | text | DO Thou, O Lord, mercifully receive the Sacrifice which we offer unto Thee: and blessed Laurence Thy Martyr interceding, set us free from the bonds of our sins. Through &c. |  | Commem., Receive &c., page 304. 3rd Secret, No. 3, page 18.
communion | chant | He that will come after me, let him deny himself, and take up his cross and follow me.
postcommunion | text | GRANT, we beseech Thee, O Lord our God, that as on the commemoration of blessed Laurence Thy Martyr we honour him in a temporal office, so we may rejoice for ever in his company. Through &c.
commemoration_postcommunion | text | WE beseech Thee, Almighty God, that we who have partaken of this heavenly Food, may, blessed Romanus Thy Martyr interceding, thereby be defended from all adversities. Through &c. 3rd P. Com., No. 3, page 29. (The Mass of St. Romanus is Laetabitur, page 304, with the Prayers as above.)

[sancti.08_10_st_lawrence]
introit | chant | PRAISE and beauty are before Him: holiness and majesty in His Sanctuary. Ps. O sing unto the Lord a new song: sing to the Lord, all the earth. | CONFESSIO et pulchritudo in conspectu ejus: sanctitas et magnificentia in sanctificatione ejus. Ps. Cantate Domino canticum novum: cantate Domino, omnis terra.
collect | text | GRANT us, we beseech Thee, Almighty God, to extinguish the flames of our vices: Thou Who unto blessed Laurence didst give a strength that overcame the fire of his torments. Through &c.
epistle | reading | dr:2Cor. 9:6-10
gradual | chant | Thou hast proved my heart, O Lord: and visited me by night. Thou hast tried me by fire: and iniquity hath not been found in me. Allel., allel. The Levite Laurence wrought a good work: who by the sight of the Cross gave sight to the blind. Alleluia. | Probasti, Domine, cor meum: et visitasti nocte. Igne me examinasti, et non est inventa in me iniquitas. Alleluia, alleluia. Levita Laurentius bonum opus operatus est, qui per signum crucis caecos illuminavit. Alleluia.
gospel | reading | dr:John. 12:24-26
offertory | chant | Praise and beauty are before Him : holiness and majesty in His Sanctuary. | Confessio et pulchritudo in conspectu ejus: sanctitas et magnificentia in sanctificatione ejus.
secret | text | RECEIVE graciously, we beseech Thee, O Lord, the Gifts which we offer; and by the interceding merits of blessed Laurence Thy Martyr, grant that they may be to us a help unto salvation. Through &c.
communion | chant | He that ministereth to me, let him follow me: and where I am, there also shall my minister be. | Qui mihi ministrat, me sequatur, et ubi sum ego, illic et minister meus erit.
postcommunion | text | WE who have been filled with this sacred Gift, suppliantly beseech Thee, O Lord, that by the intercession of blessed Laurence Thy Martyr, we may feel that that which we have celebrated in fulfilment of our bounden service, is to us an increase of Thy salvation. Through &c.

[sancti.08_11_sts_tiburtius_and_susanna]
mass_reference | ref | Mass Salus autem, p. 313, with the following prayers; Epistle, No. 1, p. 316 ; Gospel, No. 4, p. 321.
collect | text | MAY the protection of Thy holy Martyrs Tiburtius and Susanna continually guard us, O Lord: for Thou ceasest not to regard mercifully, those to whom Thou hast granted such excellent help.
secret | text | REGARD, O Lord, the prayers and Gifts of Thy people: that what is offered in this sacred Mystery, may be pleasing to Thee by the intercession of Thy Saints.

postcommunion | text | WE have received, O Lord, this pledge of our eternal redemption: may it become unto us, we beseech Thee, by the intercession of Thy holy Martyrs, a help both for this and for the life to come.
[sancti.08_12_st_clare]
mass_reference | ref | Mass, Dilexisti, page 344. (See a Special Mass for Franciscans, page 595.)

[sancti.08_13_sts_hippolytus_and_cassian]
mass_reference | ref | The Mass is Salus, p. 313, with the following Prayers.
collect | text | GRANT, we beseech Thee, Almighty God, that the worshipful solemnity of Thy blessed Martyrs Hippolytus and Cassian, may increase both our devotion and our salvation.
secret | text | REGARD, O Lord, the Gifts offered by Thy people on this festival of Thy Saints ; and may the testimony borne by them to Thy truth, profit us unto salvation.
postcommunion | text | MAY the Communion of Thy Sacrament which we have received bring us salvation, O Lord ; and confirm us in the light of Thy truth.

[sancti.08_14_vigil_of_the_assumption]
introit | ref | Vultum tuum, p. 419. The Gloria in excelsis is not said. |  | See Note V., cl. 4, p. xiii, of 'Notes and Directions.'
collect | text | O GOD, Who didst vouchsafe to choose the virginal womb of blessed Mary for Thy dwelling-place, grant, we beseech Thee, that, we, strong in her defence, may joyfully take part in her festival. O Thou that livest &c. |  | Commem. of St. Eusebius.
commemoration_collect | text | O GOD, Who year by year dost gladden us by the solemnity of blessed Eusebius Thy Confessor: mercifully grant that we, who celebrate his heavenly birthday, may, by following his example, advance unto Thee. Through &c.
lesson | ref | Ecclus. 24, As the vine, page 474.
gradual | ref | Benedicta, up to the first alleluias.
gospel | ref | Luke 11, page 292.
offertory | ref | Beata es, page 468.
secret | text | MAY the prayer of the Mother of God recommend our Gifts to Thy Clemency, O Lord : she whom Thou didst therefore translate from this world, that she might with confidence intercede with Thee for our sins. Through the same &c. |  | Commem. p. 333. Preface, No. 2, p. 15.
communion | ref | Beata viscera, page 293.
postcommunion | text | GRANT us, O merciful God, strength against our frailty : that we who forestall the festival of the holy Mother of God, may, by the help of her intercession, rise again from our iniquities. Through the same &c. |  | Commem., p. 333. (The Mass of St. Eusebius is Justus, as on Jan. 15th, p. 389, but with Collect as on p. 497.)
[sancti.08_15_assumption_bvm]
introit | chant | LET us all rejoice in the Lord, whilst celebrating this festal day in honour of the blessed Virgin Mary : for whose Assumption the Angels rejoice and praise the Son of God. Ps. My heart hath uttered a good word: I speak of my works to the King. | GAUDEAMUS omnes in Domino, diem festum celebrantes sub honore beatae Mariae Virginis: de cujus Assumptione gaudent Angeli, et collaudant Filium Dei. Ps. Eructavit cor meum verbum bonum: dico ego opera mea Regi.
collect | text | FORGIVE, we beseech Thee, O Lord, the offences of Thy servants: that we, who of ourselves cannot please Thee, may be saved by the intercession of the Mother of Thy Son our Lord: Who with Thee liveth &c.
lesson | reading | dr:Sir. 24:11-13, 15-20
gradual | chant | Because of truth, and meekness, and justice: and thy right hand shall lead thee marvellously. Hearken, O daughter, and see, and incline thine ear; for the King hath greatly desired thy beauty. Allel., allel. Mary hath been taken up into heaven : the host of Angels rejoice. Allel. | Propter veritatem, et mansuetudinem et justitiam: et deducet te mirabiliter dextera tua. Audi filia et vide, et inclina aurem tuam : quia concupivit Rex speciem tuam. Alleluia, alleluia. Assumpta est Maria in coelum: gaudet exercitus Angelorum. Alleluia.
gospel | reading | dr:Luke. 10:38-42
offertory | chant | Mary is taken up into heaven: the Angels rejoice, praising, they bless the Lord. Alleluia. | Assumpta est Maria in coelum: gaudent Angeli, collaudantes benedicunt Dominum. Alleluia.
secret | text | MAY the prayer of the Mother of God come to the aid of Thy people, O Lord: that we may experience her intercession for us in heavenly glory, whom we know to have passed out of this life to satisfy the condition of our mortality. Through the same &c. |  | Preface, No. 10, p. 17.
communion | chant | Mary hath chosen for herself the best part: which shall not be taken from her for ever. | Optimam partem elegit sibi Maria: quae non auferetur ab ea in aeternum.
postcommunion | text | WE who have been made partakers of the heavenly Table, implore Thy mercy, O Lord our God: that we who celebrate the Assumption of the Mother of God, may by her intercession be delivered from all impending evils. Through &c.

[sancti.08_16_st_joachim]
introit | chant | HE hath dispersed, He hath given to the poor, His justice endureth for ever and ever: His horn shall be exalted in glory. Ps. Blessed is the man that feareth the Lord: in His commandments he delighteth exceedingly. | DISPERSIT, dedit pauperibus, justitia ejus manet in saeculum saeculi: cornu ejus exaltabitur in gloria. Ps. Beatus vir qui timet Dominum: in mandatis ejus cupit nimis.
collect | text | O GOD, Who wert pleased that, among all Thy Saints, blessed Joachim should be the father of the Mother of Thy Son: grant, we beseech Thee, that we who celebrate his festival, may also feel his unceasing patronage. Through the same &c.
lesson | ref | Blessed is the man, page 332.
gradual | chant | He hath dispersed, he hath given to the poor: his justice endureth for ever and ever. Mighty on earth shall be his seed: the generation of the upright shall be blessed. † Allel., allel. O saintly Joachim, spouse of Anne, father of the bounteous Virgin, grant thy servants saving help. All. | Dispersit, dedit pauperibus: justitia ejus manet in saeculum saeculi. Potens in terra erit semen ejus: generatio rectorum benedicetur. † Alleluia, alleluia. O Joachim sancte conjux Annae, pater almae Virginis: hic famulis confer salutis opem. Alleluia.
gospel | ref | The Book of the generation, page 469.
offertory | chant | With glory and honour hast Thou crowned him, O Lord: and hast set him over the works of Thy hands. | Gloria et honore coronasti eum: et constituisti eum super opera manuum tuarum, Domine.
secret | text | RECEIVE, O most merciful God, the Sacrifice now offered unto Thy Majesty in honour of the holy Patriarch Joachim, the father of the Virgin Mary: that by his intercession, joined unto that of his Spouse, and of their most blessed Child, we may deserve to obtain the entire remission of our sins, and glory everlasting. Through &c. |  | Preface, No. 10, page 17.
communion | chant | A servant faithful and prudent, whom the Lord hath set over His family: that he may give them in due season the measure of wheat. | Fidelis servus et prudens, quem constituit Dominus super familiam suam: ut det illis in tempore tritici mensuram.
postcommunion | text | WE beseech Thee, Almighty God, that by the interceding merits and prayers of blessed Joachim, the father of Her who bore Thy beloved Son our Lord Jesus Christ, we may, by means of the Sacraments which we have received, deserve to become partakers of Thy grace in this life, and of Thine everlasting glory in the next. Through the same &c.

[sancti.08_17_st_hyacinth]
mass_reference | ref | Mass, Os justi, page 331: with Commemorations of the Octaves of the Assumption, p. 498 ; and of St. Laurence, as below.

[sancti.08_17_octave_day_of_st_lawrence]
introit | chant | THOU hast proved my heart, O Lord, and visited it by night: Thou hast tried me by fire, and iniquity hath not been found in me. Ps. Hearken unto my justice, O Lord: consider my supplication. | PROBASTI, Domine, cor meum, et visitasti nocte: igne me examinasti, et non est inventa in me iniquitas. Ps. Exaudi, Domine, justitiam meam: intende deprecationem meam.
collect | text | STIR up in Thy Church, O Lord, the Spirit which the blessed Levite Laurence served: that filled with the same Spirit, we may set ourselves to love that which he loved, and to put into practice that which he taught. Through our Lord ... in the unity of the same Holy Ghost &c. Commem. of the Assumption, page 498.
epistle | ref | Brethren, He that soweth &c., page 495.
gradual | chant | With glory and honour hast Thou crowned him, O Lord: And hast set him over the works of Thy hands. Allel., allel. The Levite Laurence worked a good work: he who by the sign of the Cross gave light to the blind. Alleluia. | Gloria et honore coronasti eum, Domine: Et constituisti eum super opera manuum tuarum. Alleluia, alleluia. Levita Laurentius bonum opus operatus est: qui per signum crucis caecos illuminavit. Alleluia.
gospel | ref | John 12, page 496.
offertory | ref | In virtute, page 336.
secret | text | MAY the saintly prayer of blessed Laurence commend our Sacrifice unto Thee, we beseech Thee, O Lord: that he, in whose honour it is solemnly performed, may render it acceptable by his merits. Through &c. |  | Commem., page 499. Preface, No. 10, page 17.
communion | ref | Qui vult, page 304.
postcommunion | text | WE suppliantly beseech Thee, Almighty God: that by the intercession of blessed Laurence Thy Martyr, Thou wouldest keep under Thy perpetual protection, those whom Thou hast fed with these heavenly Gifts. Through &c. Commem., page 499.
[sancti.08_18_octave_of_the_assumption]
mass_reference | ref | Mass as on the Assumption, page 498, with a Commemoration of St. Agapitus, Martyr. |  | 3rd Prayer, No. 3, page 6. In England, St. Helena: see Appendix, page 596.
commemoration_collect | text | LET Thy Church, O God, have reason to rejoice at the confidence she placeth in the intercession of blessed Agapitus Thy Martyr : and by his glorious prayers both persevere in devoutness, and endure in peace.
commemoration_secret | text | RECEIVE, O Lord, the Gifts which we bring on the solemnity of this Saint: through whose patronage we hope for deliverance.
commemoration_postcommunion | text | HAVING satisfied Thy household, O Lord, with these sacred Gifts, do Thou ever comfort us, we beseech Thee, by the intercession of him whose festival we celebrate. |  | The Mass of St. Agapitus, is Laetabitur, page 304, except the Prayers, as above, and the Gospel, John 12, page 496.

[sancti.08_19_octave_of_the_assumption_day5]
mass_reference | ref | Mass as on the feast, page 498. 2nd and 3rd Prayers, see page 5 'Octaves.'

[sancti.08_20_st_bernard]
mass_reference | ref | Mass, In medio, page 327 (Lesson, No. 1, The just shall give; Gradual, No. 1; Offert., Justus; Commun., Fidelis). Commemoration of the Assumption, p. 498. Preface, No. 10, p. 17.

[sancti.08_21_st_jane_frances_de_chantal]
mass_reference | ref | Mass, Cognovi, page 348 ; the Prayers excepted.
collect | text | ALMIGHTY and merciful God, Who unto blessed Jane Frances, kindled as she was with Thy love, didst grant a wondrous fortitude of spirit for advancing, in all the paths of life, according to the way of perfection: and Who through her wert pleased to enrich Thy Church with a new Offspring: by her merits and prayers grant, that we who, conscious of our own frailty, rely on Thy strength, may by the help of Thy heavenly grace, conquer all that is opposed to us. Through &c. Commem. of Assumption, page 498.
secret | text | MAY this health-giving Sacrifice inflame us, we beseech Thee, O Lord, with that same fire of love, which it vehemently kindled in the heart of blessed Jane Frances, consuming it in the flames of eternal charity. Through &c. |  | Commem., page 499. Preface, No. 10, page 17.
postcommunion | text | POUR down upon us, O Lord, the Spirit of Thy charity: that by the intercession of blessed Jane Frances, Thou wouldest make to despise earthly things, and with pure minds to seek after Thee, the one God, those whom Thou hast satisfied with the strength of this heavenly Bread. Through &c. Commem., page 499.

[sancti.08_22_octave_day_of_the_assumption]
mass_reference | ref | Mass as on the feast, page 498, with a Commemoration of Sts. Timothy, Hippolytus and Symphorian, Martyrs.
commemoration_collect | text | WE beseech Thee, O Lord, that being appeased, Thou wouldest impart unto us Thy help: and, by the intercession of Thy blessed Martyrs Timothy, Hippolytus and Symphorian, stretch forth upon us the right hand of Thy propitiation. Through &c.
commemoration_secret | text | MAY the Offering of Thy holy people be accepted by Thee, O Lord, for the honour of Thy Saints: by whose merits they acknowledge to have received help in tribulation. Through &c.
commemoration_postcommunion | text | SATISFIED with the plenty of this Divine Gift, we beseech Thee, O Lord our God, that by the intercession of Thy holy Martyrs Timothy, Hippolytus and Symphorian, we may ever live in the participation thereof. Through &c. |  | The Mass of Sts. Timothy &c., is Salus, page 313, with the preceding Prayers.

[sancti.08_23_st_philip_benizi]
mass_reference | ref | The Mass of St. Philip is Justus, page 335, the Collect excepted. |  | (A special Servite Service and Mass, pages 724 and 728.) See Note V., cl. 4, p. xiii.
collect | text | O GOD, Who in blessed Philip Thy Confessor hast given us an eminent example of humility: grant unto Thy servants, in imitation of him, to despise the prosperity of the world, and ever to seek after the things of heaven. Through &c. Commem. and last Gospel of the Vigil. |  | The Mass of the Vigil is, Ego autem, page 293.

[sancti.08_24_st_bartholomew]
introit | ref | Mihi autem, page 295.
collect | text | ALMIGHTY and everlasting God, Who hast bestowed upon us this day's holy and solemn joy in the festival of blessed Bartholomew Thine Apostle: grant unto Thy Church, we beseech Thee, both to love what he believed, and to preach what he taught. Through &c.
epistle | reading | dr:1Cor. 12:27-31
gradual | ref | No. 1, page 295, Constitues, with special 3rd verse.
gospel | reading | dr:Luke. 6:12-19
offertory | ref | No. 1, page 297, Mihi autem.
secret | text | WE, who celebrate the festival of Thy blessed Apostle Bartholomew, beseech Thee, O Lord, that we may receive Thy benefits by the help of him, in whose honour we offer Thee this Sacrifice of praise. Through &c. Preface, No. 11, page 18.
communion | ref | page 298, Vos qui secuti.
postcommunion | text | MAY the pledge of everlasting redemption which we have received, be unto us, we beseech Thee, O Lord, by the intercession of blessed Bartholomew Thine Apostle, a help both for this present life and for that which is to come. Through &c.

[sancti.08_25_st_louis_ix]
mass_reference | ref | Mass, Os justi, p. 331: the Prayers, Epistle and Gospel excepted.
collect | text | O GOD, Who didst transfer blessed Louis Thy Confessor from an earthly throne to the glory of the Kingdom of Heaven: do Thou, by his merits and intercession, grant that we may become partakers of the glory of that King of Kings, Jesus Christ Thy Son: Who with Thee liveth &c.
lesson | ref | The Lord led the just man, page 303.
gospel | ref | Luke 19, A certain nobleman, page 334.
secret | text | GRANT, we beseech Thee, Almighty God, that forasmuch as blessed Louis Thy Confessor spurning the pleasures of the world, set himself to please only Christ the King, so his prayer may render us acceptable unto Thee. Through the same &c.
postcommunion | text | O GOD, Who didst on earth magnify blessed Louis Thy Confessor, and make him glorious in heaven: do Thou, we beseech Thee, likewise constitute him a defender of Thy Church. Through &c.

[sancti.08_26_st_zephyrinus]
mass_reference | ref | Mass, Sacerdotes Dei, page 301, the Collect excepted.
collect | text | GRANT, we beseech Thee, Almighty God, that we who rejoice at the merits of blessed Zephyrinus Thy Martyr and Pontiff, may also be instructed by his example. Through &c.

[sancti.08_27_st_joseph_of_calasanz]
introit | chant | COME, children, hearken unto me: the fear of the Lord I will teach you. Ps. I will bless the Lord at all times: His praise shall ever be in my mouth. | VENITE, filii, audite me: timorem Domini docebo vos. Ps. Benedicam Dominum in omni tempore: semper laus ejus in ore meo.
collect | text | O GOD, Who, for the training up of youth in the spirit of understanding and piety, didst, by means of blessed Joseph Thy Confessor, vouchsafe to provide Thy Church with a new help: grant, we beseech Thee, that, by his example and intercession, we may so work and teach, as to obtain the rewards of everlasting life. Through.
lesson | ref | The Lord led the just man, page 303.
gradual | chant | The mouth of the Just shall meditate wisdom, and his tongue shall speak judgment. The law of his God is in his heart: and his steps shall not be supplanted. Alleluia, alleluia. Blessed is the man that endureth temptation : for when he hath been proved, he shall receive the crown of life. Alleluia. | Os Justi meditabitur sapientiam, et lingua ejus loquetur judicium. Lex Dei ejus in corde ipsius: et non supplantabuntur gressus ejus. Alleluia, allel. Beatus vir qui suffert tentationem: quoniam cum probatus fuerit, accipiet coronam vitae. Alleluia.
gospel | ref | Matt. 18, as on Michaelmas-day, p. 524, but only to the †.
offertory | chant | The Lord hath listened to the desire of the poor : Thine ear hath heard the preparation of their heart. | Desiderium pauperum exaudivit Dominus: praeparationem cordis eorum audivit auris tua.
secret | text | WE place upon Thine Altar, O Lord, these Gifts: which we offer, praying that they may obtain for us mercy at his intercession, by whose patronage it hath pleased Thee that we should be helped. Through &c.
communion | chant | Suffer the little children to come unto me, and forbid them not: for of such is the Kingdom of God. | Sinite parvulos venire ad me, et ne prohibueritis eos: talium est enim regnum Dei.
postcommunion | text | WE, who have been sanctified by Thy salutary Sacrament, beseech Thee, O Lord, that by the intercession of blessed Joseph Thy Confessor, we may ever advance to a greater increase of piety. Through &c.
[sancti.08_28_st_augustine]
mass_reference | ref | (A special Mass, p. 596D.) Mass, In medio, p. 327, excepting the Collect.
collect | text | GIVE ear unto our supplications, O Almighty God: and inasmuch as Thou hast vouchsafed us the hope of Thy compassionate pardon, do Thou, by the intercession of blessed Augustine Thy Confessor and Pontiff, graciously grant us the effect of Thy wonted mercy. Through &c. |  | For Commem. of St. Hermes see below.
epistle | ref | No. 3, page 328.
gradual | ref | No. 1, Os justi, page 329; with the V. at † altered to Inveni.
commemoration_collect | text | O GOD, Who in his sufferings didst strengthen blessed Hermes Thy Martyr with the virtue of constancy: grant that we, in imitation of him, may, for love of Thee, both disregard the prosperity of the world, and not dread any of its adversities. Through &c.
commemoration_secret | text | WE offer unto Thee, O Lord, this Sacrifice of praise in commemoration of Thy Saints; grant, we beseech Thee, that what conduced to their glory, may profit us unto salvation. Through &c.
commemoration_postcommunion | text | WE, O Lord, who are filled with a heavenly blessing, beseech Thy clemency, that by the intercession of blessed Hermes Thy Martyr, we may feel the benefit of the worship which we have humbly performed. Through &c. |  | The Mass of St. Hermes is Laetabitur, page 304, with the above Prayers.

[sancti.08_29_beheading_of_st_john_the_baptist]
introit | chant | I SPOKE of Thy testimonies before kings, and was not put to shame: and I meditated on Thy commandments, which I have loved exceedingly. Ps. It is good to give praise unto the Lord: and to make melody unto Thy Name, O Most High. | LOQUEBAR de testimoniis tuis in conspectu regum, et non confundebar: et meditabar in mandatis tuis, quae dilexi nimis. Ps. Bonum est confiteri Domino: et psallere nomini tuo, Altissime.
collect | text | MAY the venerated festival of Thy Precursor and Martyr, Saint John the Baptist, we beseech Thee, O Lord, afford us an effective help unto salvation. O Thou that livest &c. |  | Commem. of St. Sabina, Martyr, from Mass, Loquebar, p. 339.
lesson | reading | dr:Jer. 1:17-19
gradual | ref | Justus ut palma, p. 332, altering the V. at † to Justus germinabit.
gospel | reading | dr:Mark. 6:17-29
offertory | chant | In Thy strength, O Lord, shall the just man delight, and in Thy salvation rejoice exceedingly: his heart's desire hast Thou given him. | In virtute tua, Domine, laetabitur justus, et super salutare tuum exultabit vehementer: desiderium animae ejus tribuisti ei.
secret | text | WE beseech Thee, O Lord, that the Gifts which we offer unto Thee in memory of the passion of Thy holy Martyr John the Baptist, may, through his intercession, profit us unto salvation. Through &c. |  | Commem., page 341.
communion | chant | Thou hast placed on his head, O Lord, a crown of precious stones. | Posuisti, Domine, in capite ejus coronam de lapide pretioso.
postcommunion | text | MAY our observance of this festival of blessed John the Baptist, obtain for us, O Lord, both to reverence that which is signified in the magnificent Sacrament which we have received: and even more to rejoice in having the same expressed within us. Through &c. Commem., page 341.
[sancti.08_30_st_rose_of_lima]
mass_reference | ref | Mass, Dilexisti, page 344, the Collect excepted.
collect | text | O THOU, the Giver of all good gifts, Almighty God, Who predisposing blessed Rose by the dew of a heavenly grace, wert pleased that, in the Western Indies, she should flower forth with the beauties of virginity and patience: grant unto us Thy servants, that running in the fragrance of her sweetness, we may deserve to become the good odour of Christ: Who with Thee liveth &c. |  | A Commem. is made of Sts. Felix and Adauctus, Martyrs.
commemoration_collect | text | WE suppliantly entreat Thy Majesty, O Lord, that inasmuch as Thou dost ever gladden us by the memory of Thy Saints, so also Thou wouldest defend us by their prayers. Through &c.
commemoration_secret | text | REGARD, O Lord, the Offerings of Thy people: and grant them to feel that the Sacrifice which they with a devout mind do celebrate in honour of Thy Saints, doth profit them unto salvation. Through &c.
commemoration_postcommunion | text | FILLED with these sacred Gifts, we beseech Thee, O Lord, that, by the intercession of Thy Saints, we may ever endure in a state of thanksgiving. Through &c. |  | Where the Mass is of Sts. Felix and Adauctus, it is: Introit, Sapientiam, p. 312; Prayers, as above; Lesson, No. 2, p. 317; Gradual, No. 2, p. 319, altering the V. at † to Fulgebunt; Gospel, No. 3, p. 321; Offert., No. 2, p. 322; Comm., No. 7, p. 323.

[sancti.08_31_st_raymund_nonnatus]
mass_reference | ref | Mass, Os justi, page 331, the Collect excepted. |  | (In England, St. Aidan: see Appendix.)
collect | text | O GOD, Who unto blessed Raymund Thy Confessor didst give a wondrous zeal for the liberation of Thy faithful people from the captivity of the wicked: grant, through his intercession, that, delivered from the bonds of our sins, we may with free minds accomplish the things that are pleasing unto Thee. Through &c.

# ================= SEPTEMBER (Slice 7, L0617..L0633, pp. 510..526) =================

[sancti.09_01_st_giles]
mass_reference | ref | Mass, Os justi, page 337.
commemoration_collect | ref | Prayers as for the Holy Machabees, August 1, page 487. When Mass is of the Holy Twelve Brothers, it is as for the feast of St. Symphorosa, July 18, page 477, the Prayers excepted, which are as for the Holy Machabees, Aug. 1, page 487. |  | Commem. of the Holy Twelve Brothers, Martyrs.

[sancti.09_02_st_stephen_of_hungary]
mass_reference | ref | Mass, Os justi, page 331, the Prayers and Gospel excepted.
collect | text | GRANT unto Thy Church, we beseech Thee, Almighty God, that having had a zealous champion in blessed Stephen Thy Confessor whilst he reigned on earth, she may have him as a protector now that he is glorious in heaven. Through &c.
gospel | ref | Gospel, Luke 19, page 334.
secret | text | DO Thou, Almighty God, regard the Sacrifice which we offer; and grant that we, who celebrate the Mysteries of the Lord's Passion, may imitate that which we commemorate. Through the same &c.
postcommunion | text | GRANT, we beseech Thee, Almighty God, that we may with fitting devotion imitate the faith of blessed Stephen Thy Confessor: he who for his zeal in extending that faith, deserved to pass from an earthly realm into the glory of the Kingdom of Heaven. Through &c.

[sancti.09_05_st_laurence_giustiniani]
mass_reference | ref | Mass, Statuit, page 323.

[sancti.09_08_nativity_bvm]
mass_reference | ref | Mass as on the Visitation, p. 467, but with the changes and Commemoration (in private Masses) of St. Adrian, Mart., there indicated. When Mass is of St. Adrian, it is In virtute, p. 302.

[sancti.09_09_st_gorgonius]
mass_reference | ref | The Mass is Laetabitur, p. 304, the Prayers excepted.
collect | text | MAY Thy Saint Gorgonius, O Lord, gladden us by his intercession: and give us joy on this sacred solemnity.
secret | text | MAY the Offering of our service be pleasing to Thee, O Lord: in respect of which may the blessed Martyr Gorgonius intercede.
postcommunion | text | MAY Thine household, O God, taste and live upon this eternal Sweetness: and through Thy Martyr Gorgonius ever be refreshed by the good odour of Christ Thy Son.

[sancti.09_10_st_nicholas_of_tolentino]
mass_reference | ref | Mass, Justus ut palma, page 335.

[sancti.09_11_sts_protus_and_hyacinth]
mass_reference | ref | The Mass is Salus, page 313, the Prayers excepted.
collect | text | MAY the precious Confession of Thy blessed Martyrs Protus and Hyacinth encourage us, O Lord: and their pious intercession ever protect us.
secret | text | ON this Commemoration of Thy holy Martyrs Protus and Hyacinth, we offer unto Thee, O Lord, the Gifts which are Thy due: grant, we beseech Thee, that they may work as a remedy unto our everlasting salvation.
postcommunion | text | MAY the prayer of Thy blessed Martyrs Protus and Hyacinth, we beseech Thee, O Lord, obtain for us that the Sacraments of which we have partaken, may purify us.

[sancti.09_12_holy_name_of_mary]
introit | ref | Introit, Vultum tuum, page 419.
collect | text | GRANT, we beseech Thee, Almighty God, that Thy faithful people, who rejoice in the name and protection of the most holy Virgin Mary, may, by her loving intercession, be delivered from all evils on earth, and be worthy to reach the everlasting joys of heaven. Through &c.
mass_reference | ref | Lesson, Ecclus. 24, p. 474; Gradual, Benedicta, and the remainder of the Mass (except the Gospel) from Mass V., p. 292; Gospel, Luke 1, p. 287; Preface, No. 10, p. 17. |  | The Autumn Ember days (Wednesday, Friday, and Saturday) begin on the Wednesday after Sept. 14. See Notes VI. 2, p. xv, and VIII., p. xvii.

[sancti.09_14_exaltation_of_holy_cross]
introit | ref | Introit, Nos autem, page 432 (omitting the alleluias).
collect | text | O GOD, Who on this day dost gladden us by the yearly solemnity of the Exaltation of the Holy Cross: grant, we beseech Thee, that we, who on earth acknowledge the Mystery of the Cross of Christ, may attain unto the rewards of His Redemption in heaven. Through the same &c.
epistle | ref | Epistle, Brethren, Let this mind, page 135.
gradual | chant | Christ became obedient for us unto death: even the death of the Cross. Wherefore God also hath exalted Him, and hath given Him a Name, which is above every name. Alleluia, alleluia. O sweet Wood, that bearest such sweet nails, so sweet a burden: thou that wast alone worthy to bear the King and Lord of Heaven. Alleluia. | Christus factus est pro nobis obediens usque ad mortem: mortem autem Crucis. Propter quod et Deus exaltavit illum : et dedit illi Nomen, quod est super omne nomen. Alleluia, alleluia. Dulce lignum, dulces clavos, dulcia ferens pondera: quae sola fuisti digna sustinere Regem coelorum et Dominum. Alleluia.
gospel | reading | dr:John. 12:31-36
offertory | chant | Protect Thy people, O Lord, by the sign of the holy Cross, from the snares of all enemies: that we may exhibit to Thee a pleasing service, and that our sacrifice may be acceptable. Allel. | Protege, Domine, plebem tuam per signum sanctae Crucis ab insidiis inimicorum omnium: ut tibi gratam exhibeamus servitutem, et acceptabile fiat sacrificium nostrum. Alleluia.
secret | text | WE, who are about to be fed with the Body and Blood of Jesus Christ our Lord, by Whom the standard of the Cross was sanctified, beseech Thee, O Lord our God, that as we have been accounted worthy to worship Him, so we may for ever enjoy the effect of His salutary glory. Through the same &c. |  | Preface, No. 6, page 16.
communion | chant | By the sign of the Cross deliver us from our enemies, O Thou our God. | Per signum Crucis de inimicis nostris libera nos, Deus noster.
postcommunion | text | BE present with us, O Lord our God, and ever protect with the defence of the holy Cross those whom Thou makest to rejoice in its honour. Through &c.

[sancti.09_15_seven_sorrows_bvm]
introit | chant | THERE stood by the Cross of Jesus, His Mother and His Mother's sister Mary of Cleophas, and Salome, and Mary Magdalene. V. Woman, behold thy son, said Jesus: and to the disciple, Behold thy Mother. | STABANT juxta Crucem Jesu Mater ejus, et soror Matris ejus Maria Cleophas, et Salome, et Maria Magdalene. V. Mulier, ecce filius tuus, dixit Jesus: ad discipulum autem, Ecce mater tua. | On September 15 there is made in Low Masses a Commemoration of St. Nicomedes, as at the foot of p. 513.
collect | text | O GOD, at Whose Passion, according to Simeon's prophecy, a sword of sorrow did pierce through the most sweet soul of Mary, that glorious Virgin and Mother: mercifully grant that we, who devoutly celebrate the memory of her Sorrows, may obtain the happy effect of Thy Passion. O Thou that livest &c. |  | Collect for Sept. 15.
collect_02 | text | O GOD, at Whose Passion, according to Simeon's prophecy, a sword of sorrow did pierce through the most sweet soul of Mary, that glorious Virgin and Mother: mercifully grant, that we, who devoutly celebrate her Transfixion and Suffering, may, through the glorious merits and prayers of all the Saints who stood faithfully beneath the Cross, obtain the happy effect of Thy Passion. O Thou that livest &c. |  | Collect for Passion Friday. Commemoration of the Lenten week-day, and its Gospel as last Gospel.
collect_03 | text | WE beseech Thee, O Lord Jesu Christ, that both now, and at the hour of our death, the blessed Virgin Mary Thy Mother may intercede for us with Thy Clemency: she whose most holy soul was, in the hour of Thy Passion, pierced by a sword of sorrow. O Thou that livest &c. |  | Collect for Votive Masses.
lesson | reading | dr:Jdt. 13:22-25
gradual | chant | Sad and to be pitied art thou, O Virgin Mary, standing by the Cross of the Redeemer, the Lord Jesus thy Son. Virgin Mother of God, He Whom the whole world cannot take, the Author of life made man, endureth this torture of the Cross. † Allel., all. Blessed Mary, the Queen of heaven, and Lady of the world, stood sorrowful by the Cross of our Lord Jesus Christ. O all ye that pass by the way attend and see: if there be sorrow like unto my sorrow. | Dolorosa et lacrymabilis es, Virgo Maria, stans juxta Crucem Domini Jesu Filii tui Redemptoris. Virgo Dei genitrix, quem totus non capit orbis, hoc Crucis fert supplicium auctor vitae factus homo. † Alleluia, alleluia. (Tract.) Stabat sancta Maria, coeli Regina, et mundi Domina, juxta Crucem Domini nostri Jesu Christi dolorosa. O vos omnes, qui transitis per viam, attendite et videte: si est dolor, sicut dolor meus. | 1. From Trinity Sunday to Septuagesima the following Verses are said as a Gradual.¶2. From Septuagesima to Palm-Sunday they are said as a Gradual and Tract: all the alleluias being omitted.¶3. During Easter-time, they are said from † only (adding alleluia before 'O vos omnes' / 'O all ye').
sequence_01 | chant | At the Cross her station keeping, // Stood the mournful Mother weeping // Close to Jesus to the last. // Through her soul His sorrow sharing, // All His bitter anguish bearing, // Now at length the sword had pass'd. | STABAT Mater dolorosa // Juxta Crucem lacrymosa, // Dum pendebat Filius. // Cujus animam gementem, // Contristatam et dolentem, // Pertransivit gladius. | In Votive Masses the following Sequence is omitted: and then, if outside Septuagesima &c., an alleluia is said at the end of the Gradual.
sequence_02 | chant | Oh, how sad and sore distressed // Was that Mother highly blessed // Of the sole-begotten One! // Christ above in torment hangs; // She beneath beholds the pangs // Of her dying glorious Son. | O quam tristis et afflicta // Fuit illa benedicta // Mater Unigeniti. // Quae moerebat et dolebat, // Pia Mater, dum videbat // Nati poenas inclyti.
sequence_03 | chant | Is there one who would not weep, // Whelm'd in miseries so deep, // Christ's dear Mother to behold? // Can the human heart refrain // From partaking in her pain, // In that Mother's pain untold? | Quis est homo qui non fleret, // Matrem Christi si videret // In tanto supplicio ? // Quis non posset contristari, // Christi Matrem contemplari // Dolentem cum Filio!
sequence_04 | chant | Bruis'd, derided, curs'd, defil'd, // She beheld her tender Child // With the cruel scourges rent. // Saw Him hang in desolation, // For the sins of His own nation, // Till His spirit forth He sent. | Pro peccatis suae gentis // Vidit Jesum in tormentis, // Et flagellis subditum. // Vidit suum dulcem Natum // Moriendo desolatum, // Dum emisit spiritum.
sequence_05 | chant | O thou Mother, fount of love, // Touch my spirit from above, // Make my heart with thine accord. // Make me feel as thou hast felt: // Make my soul to glow and melt // With the love of Christ my Lord. | Eia, Mater, fons amoris, // Me sentire vim doloris // Fac, ut tecum lugeam. // Fac ut ardeat cor meum // In amando Christum Deum, // Ut sibi complaceam.
sequence_06 | chant | Holy Mother, pierce me through, // In my heart each wound renew // Of my Saviour crucified. // Let me share with thee His pain, // Who for love of me was slain, // Who for me in torments died. | Sancta Mater, istud agas, // Crucifixi fige plagas // Cordi meo valide. // Tui Nati vulnerati, // Tam dignati pro me pati, // Poenas mecum divide.
sequence_07 | chant | Let me mingle tears with thee, // Mourning Him Who died for me, // All the days that I may live. // By the Cross with thee to stay, // There with thee to weep and pray, // This, I thee entreat to give. | Fac me tecum pie flere, // Crucifixo condolere, // Donec ego vixero. // Juxta Crucem tecum stare, // Et me tibi sociare // In planctu desidero.
sequence_08 | chant | Virgin of all virgins best, // Listen to my fond request, // Let me share that grief of thine. // Let me, to my latest breath, // In my body bear the death // Of the Son, the Lord divine. | Virgo virginum praeclara, // Mihi jam non sis amara; // Fac me tecum plangere. // Fac ut portem Christi mortem, // Passionis fac consortem, // Et plagas recolere.
sequence_09 | chant | Wounded with His every wound, // Steep my soul till it hath swoon'd // In His very blood away. // To my prayer, O Virgin, turn // Lest in cruel flames I burn, // Doomed on that great Judgment day. | Fac me plagis vulnerari, // Fac me Cruce inebriari, // Et cruore Filii. // Flammis ne urar succensus, // Per te, Virgo, sim defensus // In die judicii.
sequence_10 | chant | Christ, when I am summoned hence // Be Thy Mother my defence, // Be Thy Cross my victory. // While my body here decays, // May my soul Thy goodness praise, // Safe in Paradise with Thee. Amen. | Christe, cum sit hinc exire, // Da per Matrem me venire // Ad palmam victoriae. // Quando corpus morietur, // Fac ut animae donetur // Paradisi gloria. Amen.
gospel | reading | dr:John. 19:25-27 |  | Alleluia: if not between Septuagesima and Palm-Sunday.
offertory | chant | Be mindful, O Virgin, Mother of God when standing in the sight of the Lord, to speak good things for us: that He may turn away His anger from us. | Recordare, Virgo Mater Dei, dum steteris conspectu Domini, ut loquaris pro nobis bona: et avertat indignationem suam a nobis.
secret | text | WE offer unto Thee, O Lord Jesu Christ, our prayers and Sacrifices: humbly entreating that we who, with prayer, celebrate the Transfixion of the most sweet soul of blessed Mary Thy Mother, may, by the multiplied and most loving intercession of her and of the Saints who with her gathered under the Cross, have our reward with the Blessed: through the merits of Thy Death, Who livest and reignest &c. |  | Preface, No. 10, page 17 ('on the Transfixion').
communion | chant | Happy the senses of the blessed Virgin Mary: she who beneath the Lord's Cross, obtained, without dying, the palm of martyrdom. | Felices sensus beatae Mariae Virginis: qui sine morte meruerunt martyrii palmam sub Cruce Domini.
postcommunion | text | MAY the Sacrifice of which we have partaken in devout celebration of the Transfixion of Thy Virgin-Mother, obtain for us from Thy clemency, O Lord Jesu Christ, the effect of all salutary good. O Thou that livest &c.
commemoration_collect | text | BE present with Thy people, O Lord: and grant that they who celebrate the splendid merits of blessed Nicomedes Thy Martyr, may ever have his help in imploring Thy mercy. Through &c. |  | Commemoration of St. Nicomedes, Martyr (Sept. 15).
commemoration_secret | text | GRACIOUSLY accept, O Lord, the Gifts which we offer: and may the prayer of the blessed Martyr Nicomedes commend them unto Thy Majesty. Through &c.
commemoration_postcommunion | text | MAY the Sacraments of which we have partaken purify us, O Lord: and blessed Nicomedes Thy Martyr interceding, render us free from all vices. Through &c. |  | The Mass of St. Nicomedes is In virtute, page 302, with the above Prayers.

[sancti.09_16_sts_cornelius_and_cyprian]
mass_reference | ref | See Notes VI., Cl. 2, p. xv; VIII., p. xvii. Mass, Intret, p. 309. |  | The one Pope, the other Bishop of Carthage.
commemoration_collect | text | GRANT, O Lord, a glad effect to our prayers: that we who year by year devoutly celebrate the day of the passion of Thy holy Martyrs Euphemia, Lucy and Geminianus, may also imitate the constancy of their faith. |  | Commem. of Sts. Euphemia, Lucy and Geminianus, Marts.¶3rd Collect, No. 6, page 6.
commemoration_secret | text | GRACIOUSLY hearken, we beseech Thee, O Lord, unto the vows of Thy people: and make us to be gladdened by the suffrages of those whose festival Thou grantest us to celebrate. |  | 3rd Secret, No. 6, page 13.
commemoration_postcommunion | text | HEAR our prayers, O Lord, and grant that we may be encouraged by the continual help of Thy holy Martyrs Euphemia, Lucy and Geminianus, whose feast we solemnly celebrate. |  | 3rd P. Com., No. 6, page 29.¶The Mass of Sts. Euphemia &c. is likewise Intret, page 309, but with the Prayers as above, and the Gospel, Luke 6, page 313.

[sancti.09_17_stigmata_of_st_francis]
introit | ref | Introit, Mihi autem, page 527. |  | See Notes VI., Cl. 2, p. xv; VIII., p. xvii.
collect | text | O LORD JESUS CHRIST, Who, when the world was growing cold, in order to inflame our hearts with the fire of Thy love, didst in the body of the most blessed Francis renew the sacred marks of Thy Passion: grant graciously that by his merits and prayers, we may ever bear our Cross, and bring forth worthy fruits of penitence. O Thou that livest &c.
mass_reference | ref | Epistle and Gradual as on Oct. 4, p. 528. Gospel, Matt. 16, p. 302. Offert., Secret and Com., as on Oct. 4, page 528.
postcommunion | text | O GOD, Who didst in many ways shew forth the wondrous Mysteries of the Cross in blessed Francis Thy Confessor: grant us, we beseech Thee, ever to follow the example of his devotion, and to find protection in an assiduous meditation of that Cross. Through &c.

[sancti.09_18_st_joseph_of_cupertino]
introit | chant | THE love of God is honourable wisdom: and they to whom she shall shew herself, love her by the sight and by the knowledge of her great works. Ps. How lovely are Thy tabernacles, O Lord of hosts! my soul longeth and fainteth for the courts of the Lord. | DILECTIO Dei honorabilis sapientia: quibus autem apparuerit in visu, diligunt eam in visione, et in agnitione magnalium suorum. Ps. Quam dilecta tabernacula tua, Domine virtutum! concupiscit et deficit anima mea in atria Domini. | See Notes VI., Cl. 2, p. xv; VIII., p. xvii.
collect | text | O GOD, Who, when Thine only-begotten Son was lifted up from the earth, wert pleased that all things should be drawn unto Him: graciously grant that, by the merits and example of Thy seraphic Confessor Joseph, we, soaring above all earthly lusts, may be made worthy to attain unto Him Who with Thee liveth &c.
epistle | ref | Epistle, 1 Cor. 13, page 94, Brethren, if I speak, as far as the words 'or knowledge be destroyed,' in the 6th line, page 95.
gradual | ref | Gradual, Domine, praevenisti, page 337, altering the V. at dagger to Oculus Dei.
gospel | ref | Gospel, Matt. 22, as on 19th Sunday after Pentecost, page 273.
offertory | chant | As for me, when they were troublesome to me, I clothed myself with sackcloth: I humbled my soul in fasting: and my prayer shall be turned into my bosom. | Ego autem cum mihi molesti essent, induebar cilicio: humiliabam in jejunio animam meam; et oratio mea in sinu meo convertetur.
secret | ref | Secret, We offer unto Thee, page 333.
communion | chant | I am poor and suffering: Thy salvation, O God, hath set me up. I will praise the Name of God with song: and magnify Him with praise. | Ego sum pauper et dolens: salus tua, Deus, suscepit me. Laudabo nomen Dei cum cantico, et magnificabo eum in laude.
postcommunion | ref | P. Com., Refreshed, page 333.

[sancti.09_19_sts_januarius_and_companions]
mass_reference | ref | Mass, Salus, p. 313. |  | See Notes VI., Cl. 2, p. xv; VIII., p. xvii.

[sancti.09_20_sts_eustace_and_companions]
mass_reference | ref | Mass, Sapientiam, p. 312. Commem. of Vigil from the Mass, Ego autem, page 293. Gospel of Vigil as Last Gospel. Mass of the Vigil: Ego autem, page 293, the Gospel excepted. For 2nd and 3rd Prayers, see page 5. |  | See Notes V., Cl. 4, p. xiii; VI., Cl. 2, p. xv; VIII., p. xvii.
gospel | reading | dr:Luke. 5:27-32

[sancti.09_21_st_matthew]
introit | chant | THE mouth of the Just shall meditate wisdom, and his tongue shall speak judgment: the law of his God is in his heart. Ps. Be not covetous of evil-doers: nor envy them that work iniquity. | OS Justi meditabitur sapientiam, et lingua ejus loquetur judicium: lex Dei ejus in corde ipsius. Ps. Noli aemulari in malignantibus; neque zelaveris facientes iniquitatem.
collect | text | GRANT us, O Lord, the help of the prayers of blessed Matthew, the Apostle and Evangelist that what of ourselves we are not able to obtain, may be granted to us through his intercession. Through &c.
lesson | ref | Lesson, Ezech. 1, As for the likeness &c., page 295.
gradual | chant | Blessed is the man that feareth the Lord: in His commandments he hath great delight. Mighty on earth shall be his seed: the generation of the upright shall be blessed. Allel., allel. The Apostles glorious choir doth praise Thee, O Lord. Alleluia. | Beatus vir qui timet Dominum: in mandatis ejus cupit nimis. Potens in terra erit semen ejus: generatio rectorum benedicetur. Alleluia, alleluia. Te gloriosus Apostolorum chorus laudat, Domine. Alleluia.
gospel | reading | dr:Matt. 9:9-13
offertory | chant | Thou hast set on his head, O Lord, a crown of precious stones: life he asked of Thee, and Thou didst grant it to him. Alleluia. | Posuisti, Domine, in capite ejus coronam de lapide pretioso: vitam petiit a te, et tribuisti ei. Alleluia.
secret | text | MAY the Oblation of Thy Church, we beseech Thee, O Lord, be commended unto Thee through the supplication of blessed Matthew the Apostle and Evangelist, by whose splendid teaching she is instructed. Through &c. |  | Preface, No. 11, page 18.
communion | chant | Great is his glory in Thy salvation; glory and great beauty shalt Thou lay upon him, O Lord. | Magna est gloria ejus in salutari tuo: gloriam et magnum decorem impones super eum, Domine.
postcommunion | text | WE who have received these Sacraments, beseech Thee, O Lord, that by the help of blessed Matthew, Thine Apostle and Evangelist, the Mysteries which we have celebrated in his honour, may profit us as a remedy. Through &c.

[sancti.09_22_st_thomas_of_villanova]
mass_reference | ref | Mass, Statuit, page 323; the Collect excepted.
collect | text | O GOD, Who didst adorn the blessed Pontiff Thomas with the virtue of a most lively compassion for the poor: we beseech Thee, through his intercession, graciously to expend upon all who invoke Thee, the wealth of Thy compassion. Through &c.
commemoration_collect | text | GRANT us, we beseech Thee, Almighty God, to be gladdened by the joyful solemnity of Thy holy Martyrs Mauritius and his Companions; that we, who rely on their helping prayers, may glory in their martyrdom. Through &c. |  | Commemoration of St. Mauritius and his Companions, Martyrs.
commemoration_secret | text | REGARD, we beseech Thee, O Lord, the Gifts which we lay before Thee in remembrance of Thy holy Martyrs Mauritius and his Companions; and grant that by the prayers of those in honour of whom they are pleasing unto Thee, their effect may ever endure with us. Through &c.
commemoration_postcommunion | text | REFRESHED by these heavenly Sacraments and joys, we suppliantly beseech Thee, O Lord, that we may be protected by the help of those in whose triumphs we glory. Through &c. |  | The Mass of Sts. Mauritius &c. is Intret, page 309, but the Prayers are as above, and the Epistle, Apoc. 7, No. 4, page 317.

[sancti.09_23_st_linus]
mass_reference | ref | Mass, Statuit, page 298, all except the Prayers, which are taken from the Mass, Sacerdotes, page 301.
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that we who honour the heavenly birthday of blessed Thecla, Thy Virgin and Martyr, may both rejoice in this yearly solemnity, and also profit by the example of so great a faith. |  | Commemoration of St. Thecla, Virgin and Martyr.
commemoration_secret | ref | Secret, Receive, and P. Com., May the Mysteries, page 341. |  | The Mass of St. Thecla is Loquebar, p. 339, with the above Collect.

[sancti.09_24_our_lady_of_ransom]
mass_reference | ref | Mass, Salve, No. V., page 290, but with the special Collect.

[sancti.09_26_sts_cyprian_and_justina]
mass_reference | ref | Mass, Salus autem, page 313, the Prayers excepted.
collect | text | MAY the help of the blessed Martyrs Cyprian and Justina continue to protect us, O Lord: since Thou ceasest not to look mercifully on those to whom Thou grantest the aid of such help. Through &c.
secret | ref | Secret, We offer, and P. Com., Grant us, page 313.

[sancti.09_27_sts_cosmas_and_damian]
mass_reference | ref | Introit, Lesson and Gospel, from the Mass, Sapientiam, p. 312.
collect | text | GRANT, we beseech Thee, Almighty God, that we who celebrate the heavenly birthday of Thy holy Martyrs Cosmas and Damian, may, by their intercession, be delivered from all impending evils. Through &c.
gradual | ref | Gradual, Clamaverunt, p. 314, changing the V. at dagger to Haec est.
offertory | ref | Offertory, No. 5, page 322, Gloriabuntur.
secret | text | MAY the loving prayer of Thy Saints not be wanting to us, O Lord: and both commend our Gifts, and ever obtain for us Thy pardon. Through &c.
communion | ref | Comm., No. 6, page 323, Posuerunt.
postcommunion | text | WE beseech Thee, O Lord, that the participation vouchsafed to them in this heavenly Banquet, as also the intercession granted to them of the Saints, may protect Thy people. Through &c.

[sancti.09_28_st_wenceslas]
mass_reference | ref | Mass, In virtute, page 302, the Collect and Gospel excepted.
collect | text | O GOD, Who by the victory of martyrdom didst transfer blessed Wenceslas from an earthly princedom to the glory of Heaven: do Thou, through his prayers, preserve us from every adversity, and grant us the enjoyment of his fellowship. Through &c.
gospel | ref | Gospel, Matt. 16, page 302.

[sancti.09_29_st_michael]
introit | chant | BLESS the Lord, all ye His Angels: ye that are mighty in strength, and execute His word, hearkening unto the voice of His bidding. (Alleluia, alleluia.) Ps. Bless the Lord, O my soul: and all that is within me, bless His holy Name. | BENEDICITE Dominum, omnes Angeli ejus: potentes virtute, qui facitis verbum ejus, ad audiendam vocem sermonum ejus. (Alleluia, alleluia.) Ps. Benedic, anima mea, Domino: et omnia quae intra me sunt, nomini sancto ejus. | The following Mass is also said on the feast of the Apparition (8th May), and in Votive Masses of St. Michael: the Alleluias in brackets being added during Easter-time only.
collect | text | O GOD, Who in a wondrous order disposest the ministry of Angels and of men: mercifully grant that they who, ministering, ever stand before Thee in heaven, may protect our lives upon earth. Through &c.
lesson | reading | dr:Rev. 1:1-5
gradual | chant | Bless the Lord, all ye His Angels: ye that are mighty in strength, that do His will. Bless the Lord, O my soul: and all that is within me, bless His holy Name. † Alleluia, alleluia. Holy Archangel Michael, defend us in the battle: that we may not perish in the tremendous judgment. Alleluia. | Benedicite Dominum, omnes Angeli ejus: potentes virtute, qui facitis verbum ejus. Benedic, anima mea, Dominum: et omnia interiora mea, nomen sanctum ejus. † Alleluia, alleluia. Sancte Michael Archangele, defende nos in proelio: ut non pereamus in tremendo judicio. Alleluia. | During Easter-time the Gradual is said from † only.
alleluia | chant | The sea was moved, and the earth trembled: when the Archangel Michael descended from heaven. Allel. | Concussum est mare, et contremuit terra: ubi Archangelus Michael descendit de coelo. Alleluia. | During Easter-time the following Verse is added.
gospel | reading | dr:Matt. 18:1-10
offertory | chant | The Angel stood near the Altar of the Temple, having a golden censer in his hand; and there was given to him much incense, and the smoke of the perfume ascended before God. Alleluia. | Stetit Angelus juxta aram templi, habens thuribulum aureum in manu sua: et data sunt ei incensa multa, et ascendit fumus aromatum in conspectu Dei. Alleluia.
secret | text | WE offer Thee, O Lord, this Sacrifice of Praise, humbly beseeching, that by the suffrages of the Angels interceding for us, Thou wouldest both graciously accept it, and grant that it may conduce to our salvation. Through &c.
communion | chant | All ye Angels of the Lord, bless ye the Lord: sing ye a hymn, and highly exalt Him for ever. (Allel.) | Benedicite, omnes Angeli Domini, Dominum: hymnum dicite et superexaltate eum in saecula. (Allel.)
postcommunion | text | TRUSTING in the intercession of Thy blessed Archangel Michael, we humbly beseech Thee, O Lord, that what we have touched with our mouths, we may also receive into our souls. Through &c.

[sancti.09_30_st_jerome]
mass_reference | ref | Mass, In medio, page 327 (Epistle, No. 3, and Gradual, No. 1), the Prayers excepted.
collect | text | O GOD, Who in blessed Jerome Thy Confessor wert pleased to endow Thy Church with a most eminent Teacher for the expounding of Holy Writ: grant, we beseech Thee, that, his merits interceding, that which he both by word and work did teach, we, by Thy help, may be able to put into practice. Through &c.
secret | text | GRANT, we beseech Thee, O Lord, that by means of these Thy heavenly Gifts, we may render Thee the ready service of our minds: that the presents which we bring, may, blessed Jerome Thy Confessor interceding, work out for us both health and glory. Through &c.
postcommunion | text | FILLED with this heavenly Food, we beseech Thee, O Lord, that, blessed Jerome Thy Confessor interceding, we may deserve to obtain the grace of Thy mercy. Through &c. |  | For October 1 to 7 see pages 526B to 529.







# ================= OCTOBER-NOVEMBER (Slices 8-9, L0633..L0660, pp. 526..552A) =================

[sancti.10_01_st_remigius]
mass_reference | ref | Mass, Statuit, page 323.

[sancti.10_02_guardian_angels]
introit | ref | Introit, Benedicite, as on Michaelmas Day, page 523.
collect | text | O GOD, Who with unspeakable providence vouchsafest to send Thy holy Angels to keep watch over us: grant unto Thy suppliants, both ever to be defended by their protection, and to rejoice in their everlasting fellowship. Through &c.
lesson | reading | dr:Exod. 23:20-23
gradual | chant | God hath given His Angels charge over thee: that they keep thee in all thy ways. In their hands shall they bear thee up: lest thou ever dash thy foot against a stone. † Alleluia, alleluia. Bless the Lord, all ye His Hosts: ye ministers of His, that do His will. Alleluia. | Angelis suis Deus mandavit de te: ut custodiant te in omnibus viis tuis. In manibus portabunt te: ne umquam offendas ad lapidem pedem tuum. † Alleluia, alleluia. Benedicite Domino, omnes virtutes ejus: ministri ejus, qui facitis voluntatem ejus. Alleluia. | In Votive Masses from Septuagesima to Holy Week the above Gradual is said as far as †, and then the Tract, Benedicite Dominum, page 356. In Votive Masses during Easter-time the Gradual, No. 1, page 355, is said from †, with the additional Verse, No. 3, page 356.
gospel | ref | Gospel, Matt. 18, as on Michaelmas Day, page 524.
offertory | chant | Bless the Lord, all ye His Angels: ye ministers of His, that do His word, hearkening unto the voice of His bidding. | Benedicite Dominum, omnes Angeli ejus: ministri ejus, qui facitis verbum ejus, ad audiendam vocem sermonum ejus.
secret | text | RECEIVE, O Lord, the Gifts which we bring in veneration of Thy holy Angels: and mercifully grant, that by their constant patronage, we may be delivered from present dangers and attain unto everlasting life. Through &c.
communion | ref | Comm., Benedicite, page 525.
postcommunion | text | WE have partaken of these divine Mysteries, O Lord, rejoicing on this festival of Thy holy Angels: grant, we beseech Thee, that by their protection, we may ever be delivered from the snares of our enemies and defended against all adversities. Through &c. |  | Oct. 3. In England, St. Thomas of Hereford: see Appendix.

[sancti.10_04_st_francis_of_assisi]
introit | chant | GOD forbid that I should glory, save in the Cross of our Lord Jesus Christ: by Whom the world is crucified unto me, and I unto the world. Ps. I have cried unto the Lord with my voice: with my voice have I made supplication unto Him. | MIHI autem absit gloriari nisi in Cruce Domini nostri Jesu Christi: per quem mihi mundus crucifixus est, et ego mundo. Ps. Voce mea ad Dominum clamavi: voce mea ad Dominum deprecatus sum. | (In Franciscan Churches &c., a special Mass: see the Appendix, p. 597.)
collect | text | O GOD, Who by the merits of blessed Francis hast enriched Thy Church with a new Offspring: grant that, in imitation of him, we may despise the things of this world, and ever find pleasure in the participation of Thy heavenly gifts. Through &c.
epistle | reading | dr:Gal. 6:14-18
gradual | chant | The mouth of the just shall meditate wisdom, and his tongue shall speak judgment. The law of his God is in his heart: and his steps shall not be supplanted. Allel., alleluia. Francis, poor and humble, enters heaven rich: he is honoured with heavenly songs. Alleluia. | Os justi meditabitur sapientiam, et lingua ejus loquetur judicium. Lex Dei ejus in corde ipsius: et non supplantabuntur gressus ejus. Allel., allel. Franciscus, pauper et humilis, coelum dives ingreditur: hymnis coelestibus honoratur. Alleluia.
gospel | ref | Gospel, Matt. 11, At that time, Jesus answering, page 320.
offertory | chant | My truth and my mercy are with him: and in my Name shall his horn be exalted. | Veritas mea et misericordia mea cum ipso: et in nomine meo exaltabitur cornu ejus.
secret | text | SANCTIFY, O Lord, the Gifts which are dedicated unto Thee: and, blessed Francis interceding, purify us from every stain of sin. Through &c.
communion | chant | A servant faithful and prudent, whom the Lord hath set over his family; that he may give them in due season the measure of wheat. | Fidelis servus et prudens, quem constituit Dominus super familiam suam: ut det illis in tempore tritici mensuram.
postcommunion | text | MAY a heavenly grace fructify Thy Church, we beseech Thee, O Lord: that Church which Thou wert pleased to adorn with the glorious merits and examples of blessed Francis Thy Confessor. Through &c.

[sancti.10_05_sts_placid_and_companions]
mass_reference | ref | Mass, Salus autem, page 313, the Collect, Secret, and P. Com. excepted, which are taken from the Mass Sapientiam, page 312.

[sancti.10_06_st_bruno]
mass_reference | ref | Mass, Os justi, page 331, the Collect and P. Com. excepted.
collect | text | GRANT us, we beseech Thee, O Lord, to be helped by the intercession of blessed Bruno Thy Confessor: that we who by our trespasses have grievously offended against Thy Majesty, may, by his merits and prayers, obtain the forgiveness of our sins. Through &c.
postcommunion | ref | P. Com., We beseech Thee, page 336.

[sancti.10_07_most_holy_rosary]
introit | chant | LET us all rejoice in the Lord, whilst celebrating this festal day in honour of the blessed Virgin Mary: on whose solemnity the Angels rejoice and praise the Son of God. Ps. My heart hath uttered a good word: I speak of my works to the King. | GAUDEAMUS omnes in Domino, diem festum celebrantes sub honore beatae Mariae Virginis: de cujus solemnitate gaudent Angeli, et collaudant Filium Dei. Ps. Eructavit cor meum verbum bonum: dico ego opera mea Regi. | In Dominican Churches, a Special Mass: see page 576.
collect | text | O GOD, Whose only-begotten Son, by His Life, Death, and Resurrection, did purchase for us the rewards of everlasting salvation: grant, we beseech Thee, that we, who meditate upon these Mysteries in the most holy Rosary of the blessed Virgin Mary, may both put into practice what they set forth, and also obtain what they promise. Through the same &c.
lesson | reading | dr:Prov. 8:22-24, 32-35
gradual | chant | Because of truth and meekness, and justice: and thy right hand shall lead thee marvellously. Hearken, O daughter, and see, and incline thine ear: for the King hath greatly desired thy beauty. Alleluia, alleluia. It is a festival of the glorious Virgin Mary of the seed of Abraham; sprung from the tribe of Juda, from David's renowned lineage. Alleluia. | Propter veritatem, et mansuetudinem et justitiam: et deducet te mirabiliter dextera tua. Audi, filia, et vide, et inclina aurem tuam: quia concupivit Rex speciem tuam. Alleluia, alleluia. Solemnitas gloriosae Virginis Mariae, ex semine Abrahae, ortae de tribu Juda, clara ex stirpe David. Alleluia.
gospel | ref | Gospel, Luke 1, page 287.
offertory | chant | In me is all grace of the way and of truth: in me is all hope of life and of virtue: I have flowered forth like a rose planted by the brooks of water. | In me gratia omnis viae et veritatis: in me omnis spes vitae et virtutis: ego quasi rosa plantata super rivos aquarum fructificavi.
secret | text | DO Thou, we beseech Thee, O Lord, render us fit suitably to offer up these Gifts: and by means of the Mysteries of the most holy Rosary, so to call back to mind the Life, the Passion, and the Glory of Thine only begotten Son, as to be made worthy of His promises: Who with Thee liveth and reigneth &c. |  | Preface No. 10, page 17; substituting "on this solemnity" or "on this festival."
communion | chant | Flower ye forth like the lily and yield ye a smell, and bring forth leaves in grace: sound forth a canticle of praise, and bless ye the Lord in His works. | Florete flores quasi lilium et date odorem, et frondete in gratiam: collaudate canticum, et benedicite Dominum in operibus suis.
postcommunion | text | WE beseech Thee, O Lord, to help us through the prayers of Thy most holy Mother, the feast of whose Rosary we are celebrating: that we may both experience the virtue of the Mysteries on which we meditate, and also obtain the effect of the Sacrament which we have received. O Thou that &c.
commemoration_collect | text | HEARKEN unto our prayers, O Lord: and blessed Mark Thy Confessor and Pontiff interceding, be Thou appeased, and grant us both pardon and peace. Through &c. |  | Commemoration, in Low Masses, of St. Mark, Pope, and of Sts. Sergius, Bacchus, Marcellus, and Apuleius, Martyrs. The Prayers here following, numbered 1, are of St. Mark; those numbered 2, of Sts. Sergius, &c.
commemoration_collect_02 | text | MAY the holy merits of Thy blessed Martyrs Sergius, Bacchus, Marcellus, and Apuleius help us, O Lord: and ever make us to glow with Thy love.
commemoration_secret | text | MAY the Offering of Thy holy people be accepted by Thee, O Lord, in honour of Thy Saints: by whose merits they acknowledge to have obtained help in trouble. Thro'.
commemoration_secret_02 | text | WE beseech Thee, O Lord, that, through the excellent prayers of Thy Saints, this Sacrifice, which we are about to offer, may appease Thy Majesty towards us.
commemoration_postcommunion | text | GRANT unto Thy faithful people, we beseech Thee, O Lord, ever to find joy in the veneration of Thy Saints, and protection in their continual prayers. Through &c.
commemoration_postcommunion_02 | text | MAY the Sacraments which we have received strengthen us, O Lord: and, by the intercession of Thy holy Martyrs Sergius, Bacchus, Marcellus, and Apuleius, shield us with a heavenly armour against all assailing iniquities. |  | The Mass of St. Mark is Sacerdotes, p. 325, with the Prayers No. 1 as above. The Mass of Sts. Sergius, &c., is Sapientiam, page 312, with the Prayers, No. 2, as above.

[sancti.10_08_st_bridget]
mass_reference | ref | Mass, Cognovi, page 348, the Collect and Epistle excepted.
collect | text | O LORD our God, Who by Thine only-begotten Son didst unto blessed Bridget disclose the hidden things of heaven: grant, through her pious intercession, that we Thy servants may rejoice exceedingly in the revelation of Thine everlasting glory. Through the same &c.
epistle | ref | Epistle, Dearly beloved, honour widows, page 350.

[sancti.10_09_sts_denis_and_companions]
mass_reference | ref | Mass, Sapientiam, page 312, the Prayers, Epistle, and Gospel excepted.
collect | text | O GOD, Who on this day didst give unto blessed Denis, Thy Martyr and Pontiff, the strength to endure his torments with constancy: and Who, for the preaching of Thy glory unto the Gentiles, wert pleased to give him Rusticus and Eleutherius as companions: grant, we beseech Thee, that we, in imitation of them, may, for the love of Thee, despise the prosperity of the world, and not dread any of its adversities. Through &c.
lesson | reading | dr:Acts. 17:22-34
gospel | ref | Gospel, Luke 12, Beware of the leaven, No 4, page 321.
secret | text | THE Gifts offered unto Thee by Thy people, in honour of Thy Saints, do Thou, we beseech Thee, O Lord, graciously receive: and sanctify us by their intercession. Through &c.
postcommunion | text | WE, who have received Thy Sacraments, beseech Thee, O Lord, that by the intercession of Thy blessed Martyrs, Denis, Rusticus, and Eleutherius, we may advance more and more towards eternal salvation. Through.

[sancti.10_10_st_francis_borgia]
mass_reference | ref | Mass, Os justi (for Abbots), page 337, the Collect excepted. In the Secret substitute 'Saint Francis' for 'Thy holy Abbot N.'; and in the P. Com., 'blessed Francis' for 'the blessed Abbot N.' |  | (In England, St. Paulinus: see Appendix.)
collect | text | O LORD JESUS CHRIST, Who art at once both the pattern and the reward of true humility: we beseech Thee, that as Thou didst enable blessed Francis to become a glorious imitator of Thee in the contempt of earthly honours, so Thou wouldest grant that we may both follow him in that imitation, and also share in his glory. O Thou that livest &c. |  | Oct. 12. In England, St. Wilfrid: see Appendix.

[sancti.10_13_st_edward_the_confessor]
mass_reference | ref | Mass, Os justi, page 331, the Collect excepted. |  | (In the City of Westminster, d1 with Octave.)
collect | text | O GOD, Who didst crown the blessed King Edward, Thy Confessor, with the glory of everlasting life: make us, we beseech Thee, so to venerate him on earth, as hereafter to reign with him in heaven. Through &c.

[sancti.10_14_st_callistus_i]
introit | ref | Introit, Sacerdotes Dei, page 301.
collect | text | O GOD, Who seest that we fail by reason of our weakness: do Thou, through the examples of Thy Saints, mercifully re-quicken us to the love of Thee. Through &c. |  | (West. City, Commem. of St. Edward.)
epistle | ref | Epistle, Heb. 5, Brethren, every high-priest, page 63, as far as the words, 'as was Aaron.'
gradual | ref | Gradual, Inveni David, p. 299, but substituting at † the V. Amavit.
gospel | ref | Gospel, Matt. 10, page 305. Offert., Veritas mea, page 300.
secret | text | MAY this mystical Oblation benefit us, O Lord: and both set us free from our offences, and confirm us in everlasting salvation. Through &c.
communion | ref | Comm., Beatus servus, page 300.
postcommunion | text | WE beseech Thee, Almighty God, that these sacred Gifts may purify us from our guilt, and by their effect enable us to live righteously. Through &c.

[sancti.10_15_st_theresa]
mass_reference | ref | Mass, Dilexisti, page 344, the Collect excepted. |  | (In Carmelite Churches, a special Mass: see Appendix.)
collect | text | HEAR us, O God of our salvation: that we who rejoice in the festival of blessed Theresa Thy Virgin, may also feed upon her heavenly doctrine, and be instructed by the affection of her pious devotion. Through &c. |  | (West. City, Commem. of St. Edward, page 531.) Oct. 16. (West. City, Of the Octave of St. Edward.)

[sancti.10_17_st_hedwige]
mass_reference | ref | Mass, Cognovi, page 348, the Collect excepted.
collect | text | O GOD, Who didst teach blessed Hedwige to turn with her whole heart from the pomps of the world to a humble following of Thy Cross: grant, that by her merits and example, we may learn to tread under foot the perishing pleasures of the world, and, in the embrace of Thy Cross, to overcome all that is opposed to us. O Thou that livest &c. |  | (West. City, Commem. of St. Edward.)

[sancti.10_18_st_luke]
introit | ref | Introit, Mihi autem, page 295.
collect | text | LET Thy holy Evangelist Luke intercede for us, we beseech Thee, O Lord: he who, for the honour of Thy Name, ever bore in his body the mortification of the Cross. Through &c.
epistle | reading | dr:2Cor. 8:16-24
gradual | ref | Gradual, No. 3, page 296, In omnem terram; with the Gospel, Luke 10, and the Offertory, Mihi autem, No. 1, page 297.
secret | text | BY the virtue of Thy heavenly Gifts, grant us, we beseech Thee, O Lord, to serve Thee with free minds: that the presents which we lay before Thee may, blessed Luke Thine Evangelist interceding, both effect our cure, and bring us unto Thy glory. Through &c. |  | Preface, No. 11, page 18. Comm., Vos qui, page 298.
postcommunion | text | GRANT, we beseech Thee, Almighty God, that what we have received from Thy holy Altar, may, by the prayers of blessed Luke Thine Evangelist, sanctify our souls, and so safeguard us from danger. Through &c.

[sancti.10_19_st_peter_of_alcantara]
mass_reference | ref | Mass, Justus, page 335, the Collect and Epistle excepted.
collect | text | O GOD, Who wert pleased to adorn blessed Peter Thy Confessor with the gifts of a wonderful penitence and of the loftiest contemplation: grant, we beseech Thee, that through his helping merits, we, by mortifying our flesh, may the more readily lay hold of heavenly things. Through &c. |  | (West. City, Commem. of St. Edward, October 13, page 531.)
epistle | ref | Epistle, Phil. 3, page 334.

[sancti.10_20_st_john_cantius]
introit | chant | THE compassion of man is towards his neighbour, but the mercy of God is upon all flesh. He that hath mercy; teacheth and correcteth as doth a shepherd his flock. Ps. Blessed is the man that hath not walked in the council of the ungodly, nor stood in the way of sinners: nor sat in the chair of pestilence. | Miseratio hominis circa proximum: misericordia autem Dei super omnem carnem. Qui misericordiam habet, docet, et erudit quasi pastor gregem suum. Ps. Beatus vir qui non abiit in consilio impiorum, et in via peccatorum non stetit: et in cathedra pestilentiae non sedit. | (West. City, Octave-day of St. Edward: Mass as on Oct. 13.)
collect | text | GRANT, we beseech Thee, Almighty God, that, advancing, after the example of blessed John the Confessor, in the knowledge of holy things, and shewing mercy unto others, we may, by his merits, obtain mercy from Thee. Through &c.
epistle | reading | dr:Jas. 2:12-17
gradual | chant | Let the mercies of the Lord give glory unto Him: and His wondrous works to the children of men. For He hath satisfied the empty soul: and filled the hungry soul with good things. Alleluia, allel. He opened his hand to the needy: and stretched out his hands to the poor. Alleluia. | Confiteantur Domino misericordiae ejus: et mirabilia ejus filiis hominum. Quia satiavit animam inanem: et animam esurientem satiavit bonis. Alleluia, alleluia. Manum suam aperuit inopi: et palmas suas extendit ad pauperem. Alleluia.
gospel | ref | Gospel, Luke 12, Let your loins be girt, page 333.
offertory | chant | With justice was I clad, and I clothed myself with my judgment, as with a vesture and a diadem. I became an eye unto the blind, and a foot to the lame: I was a father to the poor. | Justitia indutus sum: et vestivi me, sicut vestimento et diademate, judicio meo. Oculus fui caeco, et pes claudo: pater eram pauperum.
secret | text | DO Thou, we beseech Thee, O Lord, by the merits of blessed John Thy Confessor, graciously accept this Sacrifice: and grant that, loving Thee above all things, and all men for Thy sake, we may please Thee in thought and in deed. Through &c.
communion | chant | Give, and it shall be given unto you: good measure, and pressed down, and shaken together, and running over shall they give into your bosom. | Date et dabitur vobis: mensuram bonam, et confertam, et coagitatam, et supereffluentem dabunt in sinum vestrum.
postcommunion | text | WE, who have feasted on the sweetness of Thy precious Body and Blood, O Lord, suppliantly entreat Thy clemency, that by the merits and example of blessed John Thy Confessor, we may, by becoming imitators of his charity, become also fellow-sharers of his glory. O Thou that livest &c.

[sancti.10_21_st_hilarion]
mass_reference | ref | Mass, Os justi (for Abbots), page 337. Commemoration of Sts. Ursula and her Companions, Virgins and Martyrs. Prayers as for 'Many Virgins who are Martyrs,' page 343. 3rd Prayer, No. 6, page 6.

[sancti.10_23_most_holy_redeemer]
introit | chant | REJOICING, I will rejoice in the Lord, and my soul shall exult in my God: for He hath clothed me with the raiment of salvation, and covered me with the vesture of justice. Ps. The mercies of the Lord I will sing for ever: unto generation and generation. | GAUDENS gaudebo in Domino, et exultabit anima mea in Deo meo: quia induit me vestimentis salutis et indumento justitiae circumdedit me. Ps. Misericordias Domini in aeternum cantabo: in generationem et generationem.
collect | text | O GOD, Who didst appoint Thine only-begotten Son the Redeemer of the world: and, overcoming Death through Him, didst mercifully restore us unto life: grant that, by pondering over these benefits, we may deserve to cleave unto Thee in perpetual love, and obtain the fruit of that redemption. Through the same &c.
epistle | reading | dr:Eph. 1:3-9
gradual | chant | All the nations Thou hast made, shall come: and adore before Thee, O Lord, and glorify Thy Name. For Thou art great, and doest wondrous things: Thou art God alone. Alleluia, allel. But God is our King before the ages: He hath wrought salvation in the midst of the earth. Alleluia. | Omnes gentes quascumque fecisti venient: et adorabunt coram te, Domine, et glorificabunt nomen tuum. Quoniam magnus es tu, et faciens mirabilia: tu es Deus solus. Alleluia, alleluia. Deus autem Rex noster ante saecula: operatus est salutem in medio terrae. Alleluia.
gospel | reading | dr:John. 3:13-15, 17-18
offertory | chant | I am the salvation of the people, saith the Lord: from whatever tribulation they shall cry unto me, I will hear them, and be their God for ever. Alleluia. | Salus populi ego sum, dicit Dominus: de quacumque tribulatione clamaverint ad me, exaudiam eos, et ero illorum Deus in perpetuum. Alleluia.
secret | text | ACCEPT, we beseech Thee, O Lord, the Mystery of our eternal redemption which we offer unto Thee: and grant that by the intercession of the glorious merits of Thine only-begotten Son, it may ever quicken and defend us. Through the same &c. |  | Preface, No. 6, p. 16.
communion | chant | Let the mercies of the Lord give glory to Him: and His wonderful works to the children of men. Alleluia. | Confiteantur Domino misericordiae ejus: et mirabilia ejus filiis hominum. Alleluia.
postcommunion | text | WE who have been made partakers of Thy sacred Body and precious Blood, by which we have been redeemed, beseech Thee, O Lord Jesus Christ, that Thou wouldest protect Thy gifts within us: and, delivering us from the evils of this present life, bring us to the good things that never end. O Thou that livest &c.

[sancti.10_24_st_raphael]
introit | ref | Introit, Benedicite, as on Michaelmas Day, page 523.
collect | text | O GOD, Who didst give blessed Raphael the Archangel unto Thy servant Tobias for a companion on his way: grant that we Thy servants may ever be protected by his guardianship, and strengthened by his help. Through &c.
lesson | reading | dr:Tob. 12:7-15
gradual | chant | The Angel of the Lord, Raphael, took and bound the devil. Great is our Lord, and great is His power. † Alleluia, alleluia. In the sight of Angels will I sing praise unto Thee: I will worship towards Thy holy temple and give glory to Thy Name, O Lord. Alleluia. | Angelus Domini Raphael apprehendit, et ligavit daemonem. Magnus Dominus noster, et magna virtus ejus. † Alleluia, alleluia. In conspectu Angelorum psallam tibi, adorabo ad templum sanctum tuum, et confitebor nomini tuo, Domine. Alleluia.
gospel | ref | Gospel, John 5, page 110; but only as far as the asterisk.
offertory | ref | Offert. (without alleluia), Secret and Com. as on Sept. 29, p. 525.
postcommunion | text | VOUCHSAFE, O Lord God, to send to our help the holy Archangel Raphael: and may he, whom we believe to be ever ministering before Thy Majesty, present our humble prayers for Thy blessing. Through &c.

[sancti.10_25_sts_chrysanthus_and_daria]
mass_reference | ref | Mass, Intret, page 309, the Prayers, Epistle, and Gospel excepted. |  | (In England, St. John of Beverley: see Appendix.)
collect | text | MAY the prayers of Thy blessed Martyrs Chrysanthus and Daria succour us, we beseech Thee, O Lord: that we may ever experience the gracious help of those whom we venerate with our homage. Through &c.
epistle | ref | Epistle, 2 Cor. 6, Brethren, Let us exhibit ourselves; as at the end of the 4th line of page 104, and thence to the end of the Epistle.
gospel | ref | Gospel, Luke 11, No. 2, page 321.
secret | text | WE pray that the Sacrifice of Thy people may be pleasing unto Thee, O Lord: a Sacrifice which they solemnly offer on the heavenly birthday of Thy holy Martyrs Chrysanthus and Daria. Through &c.
postcommunion | text | WE, who are filled with these mystical Offerings and joys, beseech Thee, O Lord, to grant that, by the intercession of Thy holy Martyrs Chrysanthus and Daria, we may obtain a spiritual effect to the temporal act we have performed. Through &c.

[sancti.10_26_st_evaristus]
mass_reference | ref | Mass, Statuit, page 298.

[sancti.10_27_vigil_of_sts_simon_and_jude]
introit | ref | Introit, Intret, p. 309. |  | See Notes V., Cl. 4, p. xiii; VI., Cl. 2, p. xv; VIII., p. xvii.
collect | text | GRANT, we beseech Thee, Almighty God, that even as we approach the glorious birthday to heaven of Thine Apostles Simon and Jude: so they also may approach Thy Majesty, and implore for us the grace to render ourselves worthy of Thy benefits. Through &c. For 2nd and 3rd Prayers, see 'Vigils,' page 5.
mass_reference | ref | Epistle, 1 Cor. 4, page 335. Gradual, No. 5, page 320, Vindica, up to and exclusive of the alleluias. Gospel, John 15, page 307. Offert., No. 4, page 322, Exultabunt.
secret | text | WE offer our Gifts, O Lord, on the eve of the festival of Thy holy Apostles Simon and Jude: suppliantly beseeching Thee, that the hindrances, which we know our guilt doth put in the way of our Offerings being acceptable unto Thee, may be removed by the merits of these Saints. Through &c. Other Secrets, page 13.
communion | ref | Comm., No. 6, page 323, Posuerunt.
postcommunion | text | HAVING, O Lord, partaken of Thy Sacrament, we suppliantly pray, that, by the intercession of Thy holy Apostles Simon and Jude, we may receive unto life everlasting, the Mystery which we now accomplish temporally. Through &c. Other P. Coms., page 29.

[sancti.10_28_sts_simon_and_jude]
introit | ref | Introit, Mihi autem, page 295.
collect | text | O GOD, Who wert pleased to make Thy blessed Apostles Simon and Jude a means of bringing us to the knowledge of Thy Name: grant, that by endeavouring to advance in all good, we may both worthily celebrate their everlasting glory: and, by so celebrating it, increase our advance. Through &c.
epistle | ref | Epistle, Brethren, unto every one of us, page 200.
gradual | ref | Gradual, Constitues, page 295, with the special 3rd verse.
gospel | reading | dr:John. 15:17-25
offertory | ref | Offert., No. 2, page 297, In omnem.
secret | text | WE who honour the everlasting glory of Thy holy Apostles Simon and Jude, beseech Thee, O Lord, that being cleansed from our sins by means of these sacred Mysteries, we may the more worthily celebrate that glory. Through &c. Preface, No. 11, page 18.
communion | ref | Comm., Vos qui secuti, page 298.
postcommunion | text | HAVING received Thy Sacraments, we suppliantly beseech Thee, O Lord, that the Mysteries we have celebrated in memory of the venerated martyrdom of Thy blessed Apostles Simon and Jude, may, by their intercession, profit us as a spiritual remedy. Through &c.

[sancti.10_31_vigil_of_all_saints]
introit | chant | THE Saints judge the nations, and rule over the people: and the Lord their God shall reign for ever. Ps. Rejoice in the Lord, ye just: praise becometh the upright. | JUDICANT Sancti gentes, et dominantur populis: et regnabit Dominus Deus illorum in perpetuum. Ps. Exultate, justi, in Domino: rectos decet collaudatio. | See Notes V., Cl. 4, p. xiii; VI., Cl. 2, p. xv; VIII., p. xvii.
collect | text | O LORD our God, multiply upon us Thy grace: and grant that by our holy profession, we may follow on to the joy of those whose glorious solemnity we anticipate. Through &c. For other Collects, see 'Vigils,' p. 5. |  | Gloria in excelsis is not said.
lesson | reading | dr:Rev. 5:6-12
mass_reference | ref | Gradual, No. 4, p. 320, Exultabunt; but up to and exclusive of the alleluias. Gospel, Luke 6, p. 313. Offert., No.4, p. 322, Exultabunt.
secret | text | We place our offered Gifts on Thine Altar, O Lord; grant, we beseech Thee, that they may be profitable unto us through the intercession of all Thy Saints, whose coming festival we prevent. Through &c. Other Secrets, page 13.
communion | ref | Comm., No. 5, page 323, Justorum.
postcommunion | text | WE, who have celebrated Thy Sacrament, and, in anticipation, have tasted the joys of the approaching festival, beseech Thee, O Lord, that help may come to us at the prayers of those, in remembrance of whom the celebration hath been made. Through &c. Other P. Coms., page 29.

[sancti.11_01_all_saints]
introit | chant | LET us all rejoice in the Lord, whilst celebrating this feast in honour of all the Saints: at whose solemnity the Angels rejoice, and praise the Son of God. Ps. Rejoice in the Lord, ye just: praise becometh the upright. | GAUDEAMUS omnes in Domino, diem festum celebrantes sub honore Sanctorum omnium: de quorum solemnitate gaudent Angeli et collaudant Filium Dei. Ps. Exultate, justi, in Domino: rectos decet collaudatio.
collect | text | ALMIGHTY and everlasting God, Who givest us to celebrate in one Solemnity the merits of all Thy Saints: we beseech Thee to bestow upon us, through these countless Intercessors, the longed-for fulness of Thy propitiation. Through &c.
lesson | reading | dr:Rev. 7:2-12
gradual | chant | O fear the Lord, all ye His Saints: for there is no want unto them that fear Him. But they that seek the Lord shall not want any good. Alleluia, allel. Come unto me, all ye that labour and are heavy laden: and I will refresh you. Alleluia. | Timete Dominum, omnes Sancti ejus: quoniam nihil deest timentibus eum. Inquirentes autem Dominum non deficient omni bono. Allel., allel. Venite ad me omnes qui laboratis, et onerati estis: et ego reficiam vos. Alleluia.
gospel | reading | dr:Matt. 5:1-12
offertory | chant | The souls of the just are in the hand of God, and the torment of wickedness shall not touch them: in the eyes of the foolish they seemed to die, but they are in peace. | Justorum animae in manu Dei sunt, et non tanget illos tormentum malitiae: visi sunt oculis insipientium mori, illi autem sunt in pace.
secret | text | WE offer unto Thee, O Lord, the Gifts of our devotion: may they both be pleasing to Thee in honour of all the Just, and also be rendered salutary to us by Thy mercy. Through &c.
communion | chant | Blessed are the clean of heart, for they shall see God: blessed are the peace-makers, for they shall be called the children of God: blessed are they that suffer persecution, for justice' sake, for theirs is the Kingdom of Heaven. | Beati mundo corde, quoniam ipsi Deum videbunt: beati pacifici, quoniam filii Dei vocabuntur: beati qui persecutionem patiuntur propter justitiam, quoniam ipsorum est regnum coelorum.
postcommunion | text | GRANT, we beseech Thee, O Lord, unto Thy faithful people ever to rejoice in the veneration of all the Saints, and to be defended by their continual supplication. Through &c.

[sancti.11_02_all_souls]
mass_reference | ref | For the new Rubrics, respecting the three Masses, &c., on All Souls' Day, see page 565a.

[sancti.11_03_octave_of_all_saints]
mass_reference | ref | Mass as on Nov. 1: 2nd and 3rd Prayers as for 'Octaves,' p. 5. (In England, St. Winefride: see Appendix.)

[sancti.11_04_st_charles_borromeo]
mass_reference | ref | Mass, Statuit, page 323, the Collect excepted.
collect | text | LET the watchful care of blessed Charles, Thy Confessor and Pontiff, continue to be a protection unto Thy Church: that even as his pastoral solicitude brought him glory, so his intercession may ever keep us fervent in Thy love. Through, &c.
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that we who honour the memory of Thy holy Martyrs Vitalis and Agricola, may be helped by their intercession with Thee. Through &c. |  | Commemoration of the Octave, page 542, and of Sts. Vitalis and Agricola, Martyrs.
commemoration_secret | ref | Secret, Be appeased; and P. Com., May this Communion, p. 315. The Mass of these Saints is Sapientiam, page 312, but with the Prayers as above; the Epistle, Heb. 10, page 314; and the Gospel Matt. 16, page 302.

[sancti.11_05_octave_of_all_saints_days_5_to_7]
mass_reference | ref | Mass as on Nov. 1, page 541; with 2nd and 3rd Prayers, as for ‘Octaves,’ page 5.

[sancti.11_08_octave_day_of_all_saints]
mass_reference | ref | Mass as on All Saints, page 541.
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that we, who know these glorious Martyrs to have been valiant in the confession of Thy faith, may now feel them compassionate in interceding for us with Thee. Through &c. |  | Commemoration of the Four Crowned Martyrs, viz., the four brothers Severus, Severianus, Carpophorus, and Victorinus.
commemoration_secret | text | MAY Thy plentiful blessing descend upon us, O Lord: and both render our Gifts agreeable to Thee through the intercession of Thy holy Martyrs, and be to us a sacrament of redemption. Through &c.
commemoration_postcommunion | text | Refreshed by these heavenly Mysteries and joys, we suppliantly entreat Thee, O Lord, that we may be protected by the help of those in whose triumphs we glory. Through &c.

[sancti.11_09_dedication_of_st_saviour]
mass_reference | ref | This Church, now known as St. John’s Lateran, is the Cathedral of Rome, and the Metropolitan Church of the World. Mass, Terribilis, page 351. The Credo is said.
commemoration_collect | text | O GOD, Who dost surround and protect us with the glorious confession of blessed Theodore Thy Martyr, grant that we may profit by his example, and be helped by his prayer. Through &c. |  | Commemoration of St. Theodore, Martyr.
commemoration_secret | text | RECEIVE, O Lord, the prayers and sacrificial Offerings of Thy faithful people: and, blessed Theodore Thy Martyr interceding, grant that by means of this office of a pious devotion, we may pass to the glory of heaven. Through &c.
commemoration_postcommunion | text | GRANT, we beseech Thee, O Lord, through the intercession of blessed Theodore Thy Martyr, that what we partake of bodily, we may receive with pure minds. Through. |  | The Mass of St. Theodore is Laetabitur, page 304, with the preceding Prayers.

[sancti.11_10_st_andrew_avellino]
mass_reference | ref | Mass, Os justi, page 331, the Collect excepted.
collect | text | O GOD, Who in answer to blessed Andrew Thy Confessor's arduous vow to strive each day to make some further advance in virtue, didst kindle in his heart marvellous aspirations towards Thyself: grant us by his merits and intercession, so to partake of that same grace, that, ever striving after the better things, we may be happily brought to the summit of Thy glory. Through &c.
commemoration_collect | text | MAKE us, we beseech Thee, O Lord, ever to rejoice in the festival of Thy holy Martyrs Tryphon, Respicius, and Nympha; and grant that, by their prayers, we may feel the gifts of Thy protection. Through &c. |  | Commemoration of Sts. Tryphon, Respicius, and the Virgin Nympha: all Martyrs.
commemoration_secret | ref | Secret, We offer, and P. Com., Grant us, page 313. The Mass of these Saints is: Introit No. 5, p. 316, Clamaverunt. Prayers as above. Epistle, as on 4th Sunday after Pentecost, p. 235. Gradual, No. 5, p. 320, Vindica, with V. at †, altered to Pretiosa. Gospel, No. 4, p. 321. Offert., No. 2, and Comm., No. 3, p. 322.

[sancti.11_11_st_martin_of_tours]
introit | ref | Introit, Statuit, page 323.
collect | text | O GOD, Who knowest that we stand not by any strength of our own, mercifully grant that, by the intercession of blessed Martin Thy Confessor and Pontiff, we may be protected against all adversities. Through &c. Commem. of St. Menna, Martyr, from the Mass, In virtute, page 302.
epistle | ref | Epistle, Behold a great Priest, page 323.
gradual | chant | Behold a great Priest: who in his days pleased God. There was not found one like him: that kept the law of the Most High. Alleluia, alleluia. That blessed man, Saint Martin, Bishop of Tours-city, went to his rest: him Angels and Archangels, Thrones, Dominations, and Powers received into heaven. Alleluia. | Ecce Sacerdos magnus: qui in diebus suis placuit Deo. Non est inventus similis illi: qui conservaret legem Excelsi. Alleluia, allel. Beatus vir, Sanctus Martinus Urbis Turonis Episcopus requievit: quem susceperunt Angeli atque Archangeli, Throni, Dominationes et Virtutes. Alleluia.
gospel | reading | dr:Luke. 11:33-36
offertory | ref | Offert., Veritas mea, page 327.
secret | text | GRANT, O merciful God, that this salutary Oblation may both unceasingly cleanse us from our offences, and defend us from all adversities. Through &c. Commem., page 304. Commun., Beatus servus, page 327.
postcommunion | text | GRANT, we beseech Thee, O Lord our God, that the intercession of the Saints, on occasion of whose festivity we offer up these Sacraments, may render them salutary unto ourselves. Through &c. Commem., p. 304. |  | The Mass of St. Menna is Laetabitur, page 304, with Prayers from Mass, In virtute, page 302.

[sancti.11_12_st_martin_i]
mass_reference | ref | Mass, Sacerdotes Dei, page 301, but with Epistle, 1 Pet. 4, No. 6, page 318, and Gospel, Luke 14, page 299.

[sancti.11_13_st_didacus]
mass_reference | ref | Mass, Justus ut palma, page 335, the Collect excepted.
collect | text | ALMIGHTY and everlasting God, Who by a wondrous disposition dost choose the weak things of the world, to confound those that are strong mercifully grant, that we Thy humble servants may, by the gracious prayers of blessed Didacus Thy Confessor, attain to be raised to the everlasting glory of heaven. Through &c.

[sancti.11_14_st_josaphat]
introit | chant | LET us all rejoice in the Lord, whilst celebrating this feast in honour of blessed Josaphat the Martyr: at whose martyrdom the Angels rejoice and praise the Son of God. Ps. Exult, ye just, in the Lord: praise becometh the upright. | GAUDEAMUS omnes in Domino, diem festum celebrantes sub honore beati Josaphat Martyris: de cujus passione gaudent Angeli, et collaudant Filium Dei. Ps. Exultate, justi, in Domino: rectos decet collaudatio.
collect | text | STIR up in Thy Church, we beseech Thee, O Lord, that Spirit, which so filled blessed Josaphat Thy Martyr and Pontiff, that he laid down his life for the sheep: that, by his intercession, we likewise, moved and strengthened by that Spirit, may not fear to lay down our lives for the brethren. Through our Lord ... in the unity of the same Holy Ghost &c.
epistle | ref | Epistle, Heb. 5, Brethren, Every High Priest, page 63.
gradual | ref | Gradual, Inveni David, page 299, with the verse at † altered to Hic est Sacerdos.
gospel | ref | Gospel, John 10, I am the Good Shepherd, page 64.
offertory | chant | Greater love than this hath no man: that a man lay down his life for his friends. | Majorem caritatem nemo habet: ut animam suam ponat quis pro amicis suis.
secret | text | O MOST merciful God, pour down Thy blessing upon these Gifts, and confirm us in that faith, which Saint Josaphat Thy Martyr and Pontiff asserted with the shedding of his blood. Through &c.
communion | chant | I am the Good Shepherd: and I know my sheep, and mine know me. | Ego sum pastor bonus: et cognosco oves meas, et cognoscunt me meae.
postcommunion | text | GRANT, O Lord, that a spirit of fortitude may be given to us in this heavenly Banquet: that Banquet which ever strengthened blessed Josaphat Thy Martyr and Pontiff unto victory for the honour of Thy Church. Through &c.

[sancti.11_15_st_gertrude]
mass_reference | ref | Mass, Dilexisti, page 344, the Collect excepted.
collect | text | O GOD, Who in the heart of that holy Virgin Gertrude didst prepare a pleasant habitation for Thyself: do Thou through her merits and intercession mercifully wipe away the stains of our hearts, and grant us to rejoice in her company. Through &c. |  | Nov. 16. In England, St. Edmund of Canterbury: see Appendix.

[sancti.11_17_st_gregory_the_wonderworker]
mass_reference | ref | Mass, Statuit, page 323; the Gospel excepted, which is Mark 11, page 361, as far as the asterisk only. |  | (In England, St. Hugh of Lincoln: see Appendix.)

[sancti.11_18_dedication_of_sts_peter_and_paul]
mass_reference | ref | Mass, Terribilis, page 351.

[sancti.11_19_st_elizabeth_of_hungary]
mass_reference | ref | Mass, Cognovi, page 348, the Collect excepted. |  | (Mass for Franciscan Churches, page 601A.)
collect | text | DO Thou, in Thy mercy, O God, enlighten the hearts of Thy faithful people; and by the glorious prayers of blessed Elizabeth, teach us to despise the prosperity of the world, and ever to rejoice in Thy heavenly comfort. Through &c. |  | Commemoration of St. Pontian, Pope and Martyr, from the Mass Statuit, page 298. The Mass of St. Pontian is Statuit, page 298, but with Gospel, Matt. 10, page 305.

[sancti.11_20_st_felix_of_valois]
mass_reference | ref | Mass, Justus, page 335, the Collect excepted. |  | (In England, St. Edmund the Martyr; see Appendix.)
collect | text | O GOD, Who by a sign from heaven wert pleased from the wilderness to call blessed Felix Thy Confessor to the task of ransoming captives: grant, we beseech Thee, that we, being, at his intercession, delivered through Thy grace from the captivity of our sins, may be brought to our heavenly home. Through &c.

[sancti.11_21_presentation_bvm]
mass_reference | ref | Mass, Salve, No. V., page 290, but with the proper Collect there provided. In the Preface, No. 10, page 17, insert, 'on the Presentation.'

[sancti.11_22_st_cecilia]
mass_reference | ref | Mass, Loquebar, page 339, excepting what follows.
collect | text | O GOD, Who year by year dost gladden us by the solemnity of blessed Cecilia Thy Virgin and Martyr: grant, that we who venerate her with our homage, may also follow the example of her pious life. Through &c.
lesson | ref | Lesson, Ecclus. 51, O Lord my God, page 343.
gradual | chant | Hearken, O daughter, and see, and incline thine ear: for the King hath greatly desired thy beauty. With thy beauty and comeliness, set out: proceed prosperously, and reign. Alleluia, alleluia. The five prudent virgins took oil in their vessels with the lamps: and at midnight there was a cry made, Behold the Bridegroom cometh, go forth to meet Christ the Lord. Alleluia. | Audi, filia, et vide, et inclina aurem tuam: quia concupivit Rex speciem tuam. Specie tua et pulchritudine tua intende: prospere procede, et regna. Alleluia, alleluia. Quinque prudentes virgines acceperunt oleum in vasis suis cum lampadibus: media autem nocte clamor factus est, Ecce Sponsus venit, exite obviam Christo Domino. Alleluia.
gospel | ref | Gospel, Matt. 25, page 340, with the Offert., Afferentur.
secret | text | WE beseech Thee, O Lord, that by the intercession of blessed Cecilia Thy Virgin and Martyr, this Sacrifice of atonement and praise may ever render us worthy of Thy propitiation. Through &c.
communion | ref | Comm., Confundantur, page 341.
postcommunion | text | HAVING satisfied Thy household, O Lord, with these sacred Gifts, do Thou, we beseech Thee, ever cheer us by the intercession of her whose festival we celebrate. Through &c.

[sancti.11_23_st_clement_i]
introit | chant | THE Lord saith, My words which I have put into thy mouth, shall not fail from thy mouth: and thy gifts shall be accepted upon mine altar. Ps. Blessed is the man that feareth the Lord: in His commandments he hath great delight. | DICIT Dominus, Sermones mei, quos dedi in os tuum, non deficient de ore tuo: et munera tua accepta erunt super altare meum. Ps. Beatus vir qui timet Dominum: in mandatis ejus cupit nimis.
collect | text | O GOD, Who dost gladden us by the yearly solemnity of blessed Clement Thy Martyr and Pontiff: grant graciously, that we who celebrate his heavenly birthday, may likewise imitate his constancy in suffering. Through &c.
commemoration_collect | text | GRANT, we beseech Thee, Almighty God, that celebrating the solemnities of blessed Felicity Thy Martyr, we may be protected by her merits and prayers. Through &c. |  | Commem. of St. Felicity, Martyr.
epistle | ref | Epistle as on 23rd Sunday after Pentecost, page 281.
gradual | chant | The Lord hath sworn, and will not repent: Thou art a Priest for ever, after the order of Melchisedech. The Lord said unto my Lord: Sit Thou at my right hand. Allel., allel. This is a Priest whom the Lord hath crowned. Alleluia. | Juravit Dominus, et non poenitebit eum: Tu es Sacerdos in aeternum secundum ordinem Melchisedech. Dixit Dominus Domino meo: Sede a dextris meis. Alleluia, allel. Hic est Sacerdos, quem coronavit Dominus. Alleluia.
gospel | ref | Gospel, Matt. 24, page 327, with the Offert., Veritas.
secret | text | SANCTIFY, O Lord, the Gifts which are offered unto Thee: and, blessed Clement Thy Martyr and Pontiff interceding, cleanse us by means of them from the stains of our sins. Through &c.
commemoration_secret | text | MERCIFULLY regard, O Lord, the prayers of Thy people: and make us to be gladdened by her help, whose solemnity we celebrate. Through &c.
communion | ref | Comm., Beatus servus, page 327.
postcommunion | text | REFRESHED by this participation of Thy sacred Body and precious Blood, we beseech Thee, O Lord our God: that the Mystery which we celebrate with a pious devotion, we may, by the intercession of blessed Clement Thy Martyr and Pontiff, receive with a certainty of redemption. Through &c.
commemoration_postcommunion | text | WE suppliantly beseech Thee, Almighty God, that by the intercession of Thy Saints, Thou wouldest both multiply in us Thy gifts, and dispose our times according to Thy good pleasure. Through &c. |  | The Mass of St. Felicity is Me expectaverunt, page 341, with the Prayers as above.

[sancti.11_24_st_john_of_the_cross]
mass_reference | ref | Mass, Os justi, page 331, the Collect excepted.
collect | text | O GOD, Who didst make blessed John Thy Confessor an ardent lover both of complete self-denial and of Thy Cross: grant that we, ever steadfastly following his example, may obtain everlasting glory. Through &c.
commemoration_collect | text | ATTEND unto our supplications, O Lord: that we who acknowledge that our guilt is due to our own perversity; may be delivered by the intercession of blessed Chrysogonus Thy Martyr. Through &c. |  | Commemoration of St. Chrysogonus, Martyr.
commemoration_secret | text | BE appeased, we beseech Thee, O Lord, by the Gifts which are here offered: and blessed Chrysogonus Thy Martyr interceding, defend us from all dangers. Through &c.
commemoration_postcommunion | text | GRANT, O Lord, that by the partaking of Thy Sacrament, we may both be cleansed from our secret sins, and delivered from the snares of our enemies. Through &c. |  | The Mass of St. Chrysogonus is In virtute, page 302, with the above Prayers.

[sancti.11_25_st_catherine]
mass_reference | ref | Mass, Loquebar, page 339, the Collect excepted.
collect | text | O GOD, Who didst deliver the Law unto Moses on the summit of Mount Sina: and there also didst, by Thy holy Angels, miraculously place the body of blessed Catherine Thy Virgin and Martyr: grant, we beseech Thee, that by her merits and intercession we may attain unto that Mount which is Christ: Who with Thee liveth &c.

[sancti.11_26_st_silvester_abbot]
mass_reference | ref | Mass, Os justi, page 337, the Prayers excepted.
collect | text | O MOST merciful God: Thou Who, when blessed Silvester the Abbot stood before an opened sepulchre meditating on the vanity of this world, wert pleased to call him into the desert, and there adorn him with the virtues of a saintly life: do Thou, we suppliantly beseech Thee, grant, that we, following his example, may likewise despise the things of this world, and so enjoy everlasting fellowship with Thee. Through &c.
commemoration_collect | ref | Commemoration of St. Peter, Bishop of Alexandria, Martyr, from the Mass Statuit, page 298.
secret | text | WE, who now reverently offer these Gifts unto Thy Divine Majesty, beseech Thee, O Lord, to grant that we, having by a pious preparation of mind and a fitting purity of heart become imitators of blessed Silvester the Abbot, may receive devoutly the Body and Blood of Thy Son: Who with Thee liveth &c.
postcommunion | text | GRANT, we beseech Thee, O Lord, that we who have been refreshed at this Divine Banquet, may so follow in the steps of blessed Silvester the Abbot, as to receive an abundant reward, among the Saints, in the Kingdom of Thy Glory. Through &c. |  | Nov. 27. In England, St. Gregory the Wonderworker: see Nov. 17, page 548. Nov. 28. In England, St. Josaphat: see Nov. 14, page 547. Nov. 29 to Dec. 21, see p. 378. Dec. 24 to 31, see p. 48.
"""

_MANUAL = missal_sancti_repairs._parse_manual(SUMMER_MANUAL_MASSES_TEXT)
_SECTIONS = missal_sancti_repairs._parse(SUMMER_ERRATA_TEXT)


def apply_line_errata(mass_id: str, text: str) -> str:
    """Per-Mass errata applied to merged OCR paragraphs before part splitting."""
    return missal_sancti_repairs._apply(_SECTIONS.get(mass_id, []), text)


def apply_phrase_errata(text: str, latin: bool = False) -> str:
    return missal_sancti_repairs._apply(_SECTIONS.get("*la" if latin else "*", []), text)


def full_text_override(key: str) -> str:
    """Verified transcription replacing the whole node text (`<local_id>` or `<local_id>#la`)."""
    for pat, good in _SECTIONS.get(key, []):
        if pat.pattern == r"\bALL\b":
            return good
    return ""


def apply_node_errata(local_id: str, text: str) -> str:
    return re.sub(r"\s{2,}", " ", missal_sancti_repairs._apply(_SECTIONS.get(local_id, []), text)).strip()


def manual_parts(mass_id: str) -> List[ManualPart]:
    """Verified part list for one Summer Mass, or empty list when parser segments."""
    return list(_MANUAL.get(mass_id, []))


def has_rubric_override(local_id: str) -> bool:
    """Return True when a node defines an explicit `<local_id>#rub` override."""
    return f"{local_id}#rub" in _SECTIONS


def rubric_override(local_id: str) -> List[str]:
    """Verified rubric list replacing parsed rubrics of one node."""
    text = full_text_override(f"{local_id}#rub")
    return [r.strip() for r in text.split("\u00b6") if r.strip()]
