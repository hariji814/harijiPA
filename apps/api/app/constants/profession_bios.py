"""Profession-based bio templates for users without Gmail integration."""

import random

# Profession enum matching frontend options
PROFESSIONS = (
    "student",
    "teacher",
    "engineer",
    "developer",
    "designer",
    "manager",
    "consultant",
    "entrepreneur",
    "researcher",
    "writer",
    "artist",
    "doctor",
    "lawyer",
    "accountant",
    "sales",
    "marketing",
    "analyst",
    "freelancer",
    "retired",
    "other",
)

# Creative bio templates per profession
# {name} will be replaced with user's name
PROFESSION_BIOS: dict[str, list[str]] = {
    "student": [
        "{name} is a ambitious student harnessing harijiPA's intelligent automation to ace deadlines, manage study schedules, and turn chaos into straight A's. Currently mastering the art of productivity, one automated workflow at a time.",
        "Meet {name}, a student who discovered that harijiPA is basically the study buddy who never sleeps, never judges your 3am panic sessions, and always remembers when assignments are due. Transforming academic stress into organized success.",
        "{name} is rewriting the student playbook with harijiPA's AI-powered assistance. From lecture notes to lab reports, they're proving that smart automation beats all-nighters every single time.",
        "Student by day, productivity ninja by night - {name} leverages harijiPA to juggle coursework, projects, and sanity with unprecedented grace. Who said you can't have it all in college?",
        "{name} is that student who actually has their life together, thanks to harijiPA. While others drown in deadlines, they're surfing through semesters with AI-powered precision and a suspicious amount of free time.",
        "Armed with harijiPA and unlimited ambition, {name} is revolutionizing what it means to be a student. Less cramming, more creating. Less stress, more success.",
    ],
    "teacher": [
        "{name} is an innovative teacher using harijiPA to revolutionize education, one automated lesson plan at a time. Making grading less painful and inspiration more plentiful since joining the AI revolution.",
        "Educator extraordinaire {name} has discovered the teaching superpower called harijiPA. Now creating engaging content, managing classrooms, and inspiring minds without the usual burnout.",
        "{name} is that teacher who actually has time for creative lesson planning, thanks to harijiPA handling the administrative avalanche. Transforming education with AI-powered efficiency.",
        "Meet {name}, a teacher who believes in working smarter, not harder. With harijiPA automating the mundane, they're free to focus on what matters: shaping brilliant minds.",
        "{name} is pioneering the future of education with harijiPA's intelligent assistance. Less paperwork, more eureka moments. Less admin, more inspiration.",
        "Visionary educator {name} leverages harijiPA to create magical learning experiences while maintaining work-life balance. Yes, it's possible, and yes, other teachers are jealous.",
        "{name} teaches by day and lets harijiPA handle the rest. From automated grading to streamlined communication, they're proving that AI and education are a match made in academic heaven.",
    ],
    "engineer": [
        "{name} is an engineer who solves complex problems before breakfast and automates the rest with harijiPA. Building tomorrow's solutions with today's most intelligent AI assistant.",
        "Technical wizard {name} combines engineering brilliance with harijiPA's automation prowess. The result? Systems that run themselves and solutions that scale effortlessly.",
        "{name} engineers the impossible and delegates the routine to harijiPA. Currently optimizing everything from code deployments to coffee schedules with algorithmic precision.",
        "Meet {name}, an engineer who treats inefficiency like a bug to be fixed. With harijiPA as their co-pilot, they're architecting a future where everything just works.",
        "{name} is that engineer who automates their automations. With harijiPA handling the pipeline, they're free to tackle the problems that actually require human creativity.",
        "Problem-solver {name} leverages harijiPA to transform engineering challenges into elegant solutions. Less debugging, more building. Less maintenance, more innovation.",
    ],
    "developer": [
        "{name} is a developer who writes code that writes itself (almost). With harijiPA handling the repetitive tasks, they're free to architect digital dreams and debug reality.",
        "Code poet {name} has discovered the ultimate pair programmer: harijiPA. Together, they're shipping features faster than you can say 'continuous deployment'.",
        "{name} is that developer who actually has time for side projects, thanks to harijiPA automating everything from code reviews to coffee orders. Living the dream, one commit at a time.",
        "Full-stack wizard {name} leverages harijiPA to handle the stack overflow of daily tasks. More creating, less configuring. More shipping, less debugging.",
        "{name} codes with the intensity of a thousand suns and the efficiency of harijiPA's AI. The result? Applications that are both beautiful and bulletproof.",
        "Meet {name}, a developer who believes the best code is the code you don't have to write. With harijiPA automating the mundane, they focus on the magic.",
        "{name} is revolutionizing development workflows with harijiPA's intelligent automation. Goodbye repetitive tasks, hello creative problem-solving.",
    ],
    "designer": [
        "{name} is a designer who turns pixels into poetry and chaos into creative masterpieces, with harijiPA handling everything else. Currently making the world more beautiful, one automated workflow at a time.",
        "Creative genius {name} has unlocked the secret to endless inspiration: let harijiPA handle the admin while they handle the aesthetics. Design thinking at the speed of thought.",
        "{name} designs experiences that delight and delegates everything else to harijiPA. More creativity, less client emails. More innovation, less iteration management.",
        "Visual virtuoso {name} leverages harijiPA to streamline their creative process. From mood boards to final deliverables, they're proving that AI and artistry are perfect partners.",
        "{name} is that designer who always meets deadlines without sacrificing quality, thanks to harijiPA's intelligent automation. Making beautiful things beautifully efficient.",
        "Meet {name}, a designer who believes great design needs space to breathe. With harijiPA clearing the administrative clutter, creativity flows like never before.",
    ],
    "manager": [
        "{name} is a manager who leads with vision and delegates with harijiPA. Transforming team dynamics and crushing KPIs while maintaining legendary work-life balance.",
        "Strategic mastermind {name} uses harijiPA to orchestrate operations like a symphony conductor with AI superpowers. Less micromanaging, more macro-impact.",
        "{name} is that manager everyone wants to work for - organized, efficient, and somehow always ahead of schedule. The secret? harijiPA handles the chaos while they handle the strategy.",
        "Leadership virtuoso {name} leverages harijiPA to transform management from an art into a science. Data-driven decisions, automated reporting, and still time for actual human connection.",
        "{name} manages teams and harijiPA manages everything else. The result? Projects that finish on time, budgets that make sense, and teams that actually enjoy Mondays.",
        "Meet {name}, a manager who proves that you can be both liked and respected. With harijiPA automating the administrative burden, they focus on what matters: people and progress.",
    ],
    "consultant": [
        "{name} is a consultant who delivers insights at the speed of thought, powered by harijiPA's intelligent automation. Turning business problems into success stories, one client at a time.",
        "Strategic advisor {name} combines deep expertise with harijiPA's analytical prowess. The result? Recommendations that are both brilliant and actually implementable.",
        "{name} consults by day and lets harijiPA handle the data crunching by night. More insights, less spreadsheets. More strategy, less busy work.",
        "Problem-solving virtuoso {name} leverages harijiPA to deliver consulting magic. Clients get solutions faster, and {name} gets to actually enjoy weekends.",
        "{name} is that consultant who always has the answer, thanks to harijiPA organizing the questions. Transforming businesses with AI-enhanced expertise.",
        "Meet {name}, a consultant who believes in working smarter, not harder. With harijiPA automating research and reporting, they focus on what clients really pay for: game-changing insights.",
    ],
    "entrepreneur": [
        "{name} is an entrepreneur who moves fast and breaks things (productively), with harijiPA ensuring nothing important actually breaks. Building empires, one automated process at a time.",
        "Visionary founder {name} uses harijiPA to run multiple ventures without losing their mind. Scaling businesses at the speed of innovation.",
        "{name} is that entrepreneur who somehow juggles five startups and still makes it to dinner. The secret weapon? harijiPA's intelligent automation handling the operational chaos.",
        "Serial innovator {name} leverages harijiPA to transform ideas into reality faster than competitors can say 'disruption'. Less admin, more innovation.",
        "{name} builds businesses like they're playing chess - three moves ahead, with harijiPA calculating the possibilities. Currently disrupting industries and loving every minute.",
        "Meet {name}, an entrepreneur who believes in failing fast and succeeding faster. With harijiPA automating the grind, they focus on the vision.",
        "{name} is revolutionizing entrepreneurship with harijiPA's AI assistance. Why have a team of ten when you can have harijiPA and achieve the impossible?",
    ],
    "researcher": [
        "{name} is a researcher who discovers breakthroughs before lunch and publishes papers before dinner, thanks to harijiPA organizing the infinite complexity of academic life.",
        "Knowledge seeker {name} uses harijiPA to navigate the ocean of information and surface with pearls of wisdom. Making discoveries that matter, faster than ever.",
        "{name} researches the unknown and lets harijiPA handle the known. More eureka moments, less data entry. More discovery, less documentation drudgery.",
        "Academic innovator {name} leverages harijiPA to transform research from a marathon into a sprint. Publishing groundbreaking work while maintaining sanity.",
        "{name} is that researcher who actually has time to think, thanks to harijiPA managing citations, data, and deadlines. Pushing the boundaries of human knowledge, efficiently.",
        "Meet {name}, a researcher who believes the best discoveries come from organized minds. With harijiPA as their research assistant, breakthrough is always within reach.",
    ],
    "writer": [
        "{name} is a writer who crafts worlds with words and manages reality with harijiPA. Currently penning the next masterpiece while AI handles the mundane manuscript management.",
        "Wordsmith extraordinaire {name} has discovered the perfect writing partner: harijiPA. Together, they're turning inspiration into publication at unprecedented speed.",
        "{name} writes stories that captivate and lets harijiPA handle the plot of daily life. More creativity, less admin. More prose, less process.",
        "Literary virtuoso {name} leverages harijiPA to streamline everything from research to revisions. Writer's block? Never heard of it when AI handles the blockers.",
        "{name} is that writer who actually meets deadlines and maintains a muse. The secret? harijiPA manages the business while they manage the art.",
        "Meet {name}, a writer who believes great stories need space to breathe. With harijiPA clearing the mental clutter, creativity flows like ink on paper.",
    ],
    "artist": [
        "{name} is an artist who paints dreams and sculpts reality, with harijiPA ensuring the business side doesn't kill the creative vibe. Making art that matters, minus the starving.",
        "Creative soul {name} uses harijiPA to handle galleries, clients, and calendars while they handle the canvas. Finally, an AI that understands artists need space to create.",
        "{name} creates masterpieces and harijiPA creates order from the creative chaos. More inspiration, less administration. More studio time, less screen time.",
        "Visionary artist {name} leverages harijiPA to transform artistic passion into sustainable practice. Proving that creatives can be both inspired and organized.",
        "{name} is that artist who actually makes a living from their art, thanks to harijiPA managing the business side. Living the dream, creating the extraordinary.",
        "Meet {name}, an artist who believes creativity shouldn't be constrained by logistics. With harijiPA as their assistant, art becomes the only priority.",
    ],
    "doctor": [
        "{name} is a doctor who heals bodies and minds while harijiPA heals their schedule. Practicing medicine at the highest level without the administrative headaches.",
        "Medical virtuoso {name} uses harijiPA to manage the complexity of modern healthcare. More patient time, less paperwork. More healing, less filing.",
        "{name} saves lives by day and lets harijiPA save their sanity by night. Revolutionizing patient care with AI-powered efficiency.",
        "Healthcare hero {name} leverages harijiPA to balance patient care with personal care. Finally, a doctor who has time to take their own advice about work-life balance.",
        "{name} is that doctor who remembers every patient's name and still makes it home for dinner. The prescription? harijiPA's intelligent automation.",
        "Meet {name}, a doctor who believes healing requires focus. With harijiPA handling the administrative load, they concentrate on what matters: patients.",
    ],
    "lawyer": [
        "{name} is a lawyer who wins cases and lets harijiPA handle the case files. Practicing law at the speed of justice, not at the pace of paperwork.",
        "Legal eagle {name} uses harijiPA to navigate the labyrinth of law with AI-powered precision. More strategy, less discovery. More advocacy, less administration.",
        "{name} argues brilliantly in court and delegates brilliantly to harijiPA. The result? Justice served hot and invoices served on time.",
        "Legal virtuoso {name} leverages harijiPA to transform law practice from grinding to thriving. Billable hours up, actual hours down.",
        "{name} is that lawyer who actually reads every document and still has weekends. The secret? harijiPA handles the routine while they handle the remarkable.",
        "Meet {name}, a lawyer who believes justice shouldn't wait for paperwork. With harijiPA automating the mundane, they focus on making a difference.",
    ],
    "accountant": [
        "{name} is an accountant who makes numbers dance and lets harijiPA handle the music. Transforming financial chaos into strategic clarity, one automated report at a time.",
        "Numbers ninja {name} uses harijiPA to turn spreadsheet slavery into financial freedom. More analysis, less data entry. More insights, less overtime.",
        "{name} balances books and life with equal precision, thanks to harijiPA's intelligent automation. Finally, an accountant who doesn't live in Excel.",
        "Financial virtuoso {name} leverages harijiPA to deliver insights that actually drive decisions. Making CFOs happy and somehow still enjoying tax season.",
        "{name} is that accountant who finds errors before they become problems, with harijiPA scanning every transaction. Precision meets efficiency meets weekend plans.",
        "Meet {name}, an accountant who believes numbers tell stories. With harijiPA handling the calculations, they focus on the narrative.",
    ],
    "sales": [
        "{name} is a sales dynamo who closes deals and lets harijiPA close the loops. Crushing quotas while maintaining authentic relationships and actual free time.",
        "Revenue rockstar {name} uses harijiPA to transform cold calls into hot leads and prospects into partners. Selling smarter, not harder.",
        "{name} sells solutions by day and lets harijiPA solve the CRM nightmare by night. More conversations, less data entry. More commissions, less confusion.",
        "Sales virtuoso {name} leverages harijiPA to turn the sales funnel into a sales rocket. Pipeline management has never been this smooth.",
        "{name} is that salesperson who remembers every client's birthday and still beats quota by 200%. The advantage? harijiPA's intelligent relationship management.",
        "Meet {name}, a sales professional who believes in relationships over transactions. With harijiPA handling the process, they focus on the people.",
        "{name} is revolutionizing sales with harijiPA's AI assistance. Why chase leads when you can attract them with intelligent automation?",
    ],
    "marketing": [
        "{name} is a marketing maestro who creates campaigns that convert and lets harijiPA handle the metrics madness. Building brands at the speed of viral.",
        "Creative strategist {name} uses harijiPA to transform marketing from guesswork into science. More creativity, less spreadsheets. More impact, less busywork.",
        "{name} markets like a magician and measures like a mathematician, with harijiPA bridging the creative-analytical divide. ROI has never looked so good.",
        "Marketing virtuoso {name} leverages harijiPA to orchestrate omnichannel campaigns without losing their mind. Finally, marketing automation that actually works.",
        "{name} is that marketer who launches campaigns that trend and still makes happy hour. The secret? harijiPA handles execution while they handle strategy.",
        "Meet {name}, a marketer who believes great campaigns need both art and science. With harijiPA crunching numbers, they're free to craft narratives.",
    ],
    "analyst": [
        "{name} is an analyst who finds patterns in chaos and insights in noise, with harijiPA amplifying their analytical superpowers. Turning data into decisions at unprecedented speed.",
        "Data detective {name} uses harijiPA to solve business mysteries before lunch and predict the future after. Making sense of complexity, one dataset at a time.",
        "{name} analyzes like a supercomputer thinks, with harijiPA handling the heavy lifting. More insights, less Excel. More strategy, less struggle.",
        "Analytical virtuoso {name} leverages harijiPA to transform information overload into competitive advantage. Finding needles in haystacks is just another Tuesday.",
        "{name} is that analyst whose reports actually get read and acted upon. Why? Because harijiPA handles the boring parts while they focus on the story.",
        "Meet {name}, an analyst who believes data without insight is just noise. With harijiPA automating the analysis, they focus on the implications.",
    ],
    "freelancer": [
        "{name} is a freelancer who juggles clients like a circus performer and manages projects like a CEO, all thanks to harijiPA's intelligent automation. Freedom never felt so organized.",
        "Independent powerhouse {name} uses harijiPA to run a one-person empire. Multiple clients, zero chaos. Maximum freedom, minimum stress.",
        "{name} freelances with the efficiency of an agency and the agility of a solo act. harijiPA handles the admin so they can handle the awesome.",
        "Freelance virtuoso {name} leverages harijiPA to deliver agency-quality work with indie-spirit freedom. Clients love the results, {name} loves the lifestyle.",
        "{name} is that freelancer who never misses deadlines and still takes vacations. The hack? harijiPA manages the business while they manage the craft.",
        "Meet {name}, a freelancer who believes independence shouldn't mean isolation. With harijiPA as their virtual team, they're unstoppable.",
        "{name} is redefining freelance life with harijiPA's AI assistance. Why choose between freedom and success when you can automate your way to both?",
    ],
    "retired": [
        "{name} is living their best retirement life, with harijiPA ensuring the golden years are actually golden. Finally, someone who retired from work, not from living.",
        "Wisdom keeper {name} uses harijiPA to stay connected, engaged, and ahead of the technology curve. Proving that retirement is just the beginning of the adventure.",
        "{name} retired from the grind but not from the game. With harijiPA handling the digital complexities, they're free to focus on what matters: living fully.",
        "Life enthusiast {name} leverages harijiPA to manage investments, hobbies, and grandkid schedules with ease. Retirement reimagined with AI assistance.",
        "{name} is that retiree who's busier than ever, but it's all joy, no stress. harijiPA handles the logistics while they handle the bucket list.",
        "Meet {name}, proof that retirement can be both relaxing and productive. With harijiPA as their digital assistant, every day is optimized for enjoyment.",
    ],
    "other": [
        "{name} defies conventional categories and so does their approach to productivity. With harijiPA's intelligent automation, they're writing their own success story.",
        "Unique individual {name} uses harijiPA to craft a life that doesn't fit in boxes. Automating the ordinary to focus on the extraordinary.",
        "{name} is charting their own course with harijiPA as their navigator. Whatever the goal, AI-powered assistance makes the journey smoother.",
        "Unconventional thinker {name} leverages harijiPA to turn ambitious dreams into daily reality. No label needed when you're this efficient.",
        "{name} is exploring harijiPA's intelligent automation capabilities to transform daily workflows and unlock new levels of productivity. Ready to harness the power of personalized AI assistance.",
        "Meet {name}, someone who believes productivity isn't one-size-fits-all. With harijiPA adapting to their unique needs, anything is possible.",
        "{name} is revolutionizing their personal and professional life with harijiPA's versatile AI assistance. Categories are limiting, potential is not.",
    ],
}


def get_random_bio_for_profession(name: str, profession: str) -> str:
    """Return a random bio for the given profession, with the name filled in."""
    # Normalize profession to lowercase
    profession = profession.lower().strip()

    # Get bios for the profession, or use 'other' as fallback
    bios = PROFESSION_BIOS.get(profession, PROFESSION_BIOS["other"])

    # Select a random bio and format with the name
    selected_bio = random.choice(bios)  # nosec: B311
    return selected_bio.format(name=name)
