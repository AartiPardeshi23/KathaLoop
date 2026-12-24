"""Honest offline outline templates plus an opt-in, server-side OpenAI integration."""
from __future__ import annotations
import json, os, urllib.error, urllib.request

class ProviderError(Exception):
    pass

def generate_outline(title: str, premise: str, genre: str, language: str, mode: str) -> dict:
    if mode=='live':return live_outline(title,premise,genre,language)
    hooks={
      'Mystery':['The warning','The missing proof','An unexpected witness','A different motive','The confrontation','The truth'],
      'Romance':['A wrong introduction','An inconvenient promise','The honest moment','The misunderstanding','A difficult choice','A new beginning'],
      'Drama':['The rejection','The hidden cost','The evidence','The decision','The reckoning','The comeback'],
      'Thriller':['The impossible message','The false lead','The second story','The missing hour','The real choice','The answer'],
      'Fantasy':['The extraordinary rule','The first consequence','The cost','The broken promise','The sacrifice','A changed world'],
    }.get(genre,['The discovery','The complication','The revelation','The choice','The confrontation','The resolution'])
    beats=[
      'Open on a visible problem. Establish the protagonist\'s immediate goal and end with evidence that contradicts what they believe.',
      'The protagonist follows the first clue. An ally complicates the plan. End with a specific unanswered question, not an arbitrary cut.',
      'Reveal a personal cost behind the main conflict. The new information changes how the protagonist sees an important relationship.',
      'Show the antagonist\'s actual motive. Force a choice between the easy solution and the honest one.',
      'The protagonist confronts the conflict using evidence established earlier. Make the consequence of the choice clear.',
      'Resolve the central question. Show the changed relationship. End on an earned emotional payoff rather than a new unexplained mystery.'
    ]
    return {'title':title,'premise':premise,'genre':genre,'language':language,
      'mode':'template','notice':'Offline AI Studio template. No external AI model was called; customize any section before production.',
      'niche_analysis':{
        'niche':f'High-retention vertical {genre.lower()} microdrama ({language})',
        'target_audience':'Mobile-first viewers aged 18-34 who binge 60-second cliffhanger episodes',
        'hook_strategy':'Open with an immediate emotional stakes question within the first 4 seconds.'
      },
      'story_bible':{
        'tone':f'Intimate, fast-paced {genre.lower()} with sharp dialogue and visual cliffhangers',
        'visual_palette':'Deep obsidian shadows, warm tungsten practicals, crimson/gold key accents (9:16 vertical framing)',
        'continuity_rules':'Keep character wardrobe, prop states, and timeline locked across all 6 episodes.'
      },
      'metadata':{
        'tagline':f'Every second hides a secret in {title}.',
        'rating':'13+',
        'tags':[genre, language, 'Microdrama', 'Vertical Series']
      },
      'characters':[
        {'name':'Aanya','role':'Protagonist','goal':'Protect something personally important.','voice_profile':'Female · Warm, urgent, determined (en-IN-NeerjaNeural)','consistency':'One approved face, wardrobe and voice reference.'},
        {'name':'Meera','role':'Ally','goal':'Reveal an overlooked part of the truth.','voice_profile':'Female · Calm, measured, emotional depth (en-IN-NeerjaNeural)','consistency':'Keep the timeline and knowledge consistent.'},
        {'name':'Vikram','role':'Opponent','goal':'Conceal a decision with real consequences.','voice_profile':'Male · Low, controlled, defensive (en-IN-PrabhatNeural)','consistency':'A credible motive, not just an evil reaction.'}],
      'episodes':[{'number':i+1,'title':hook,'target_seconds':60,'beat':beats[i],
                   'opening':f'Write a concrete opening for "{hook}" using: {premise[:180]}',
                   'ending':'Resolve the season\'s central question.' if i==5 else 'Write a specific revelation that follows from this episode.',
                   'scene_breakdown':[
                     f'00-15s (Hook): Close-up establishing the immediate conflict of "{hook}".',
                     f'15-45s (Turn): Dialogue confrontation raising the personal stakes.',
                     '45-60s (Cliffhanger): Visual reveal or final line that forces the next episode.'
                   ],
                   'script_lines':[
                     {'speaker':'AANYA','line':f'We only have one chance to get "{hook}" right.'},
                     {'speaker':'VIKRAM','line':'You do not know what you are walking into.'}
                   ],
                   'image_prompt':f'Vertical 9:16 cinematic film still for "{title}" episode {i+1} "{hook}", {genre.lower()} mood, dramatic rim lighting, shallow depth of field, photorealistic, no text.',
                   'video_prompt':f'Slow push-in vertical 9:16 shot, tense {genre.lower()} atmosphere, subtle rain/ambient light flicker, 60fps cinematic motion.',
                   'subtitle_cues':f'1\n00:00:00.000 --> 00:00:03.500\nAANYA: We only have one chance to get "{hook}" right.'}
                  for i,hook in enumerate(hooks)],
      'production_notes':['Human approval required before publishing generated episodes.',
        'Review originality, character continuity, voice consistency, and content suitability.',
        'Use licensed or original AI visuals, neural voices, and music; record permissions before publishing.']}

def live_outline(title,premise,genre,language):
    key=os.getenv('OPENAI_API_KEY','').strip();model=os.getenv('OPENAI_MODEL','').strip()
    if not key or not model:raise ProviderError('Live generation is not configured. Set OPENAI_API_KEY and OPENAI_MODEL in config.env, then restart.')
    instructions=('You are a microdrama AI Content Studio assistant. Create an original, complete six-episode season package. '
      'Do not imitate existing shows or real people. Write in the requested language. Return only a JSON object with '
      'title, premise, genre, language, niche_analysis (niche, target_audience, hook_strategy), '
      'story_bible (tone, visual_palette, continuity_rules), metadata (tagline, rating, tags), '
      'characters (array of name, role, goal, voice_profile, consistency), '
      'episodes (six objects: number, title, target_seconds, beat, opening, ending, scene_breakdown (array of 3 strings), '
      'script_lines (array of {speaker, line}), image_prompt, video_prompt, subtitle_cues), production_notes (array of strings). '
      'Use target_seconds between 45 and 90. The final episode resolves the central conflict. Human approval is required before publishing.')
    body=json.dumps({'model':model,'instructions':instructions,'input':json.dumps({'title':title,'premise':premise,'genre':genre,'language':language}),
                     'max_output_tokens':3500,'store':False,'text':{'format':{'type':'json_object'}}}).encode()
    request=urllib.request.Request('https://api.openai.com/v1/responses',data=body,headers={
      'Authorization':'Bearer '+key,'Content-Type':'application/json'},method='POST')
    try:
        with urllib.request.urlopen(request,timeout=70) as response:payload=json.load(response)
    except urllib.error.HTTPError as exc:
        raise ProviderError(f'The AI provider returned HTTP {exc.code}. Check the model, API billing and key. No template was substituted.') from exc
    except (urllib.error.URLError,TimeoutError) as exc:
        raise ProviderError('The AI provider could not be reached. Check connectivity; no template was substituted.') from exc
    text=''.join(part.get('text','') for output in payload.get('output',[]) if output.get('type')=='message'
                 for part in output.get('content',[]) if part.get('type')=='output_text')
    try:doc=json.loads(text)
    except (ValueError,TypeError) as exc:raise ProviderError('The model returned invalid JSON. Try again; the failed response was not published.') from exc
    if not isinstance(doc,dict) or not isinstance(doc.get('episodes'),list) or len(doc['episodes'])!=6:
        raise ProviderError('The model output did not include exactly six episodes. Review the prompt/model and retry.')
    for i,e in enumerate(doc['episodes']):
        if not isinstance(e,dict) or not all(isinstance(e.get(k),str) for k in ('title','beat','opening','ending')):
            raise ProviderError('The model returned an incomplete episode. No content was published.')
        e['number']=i+1
    doc.update(mode='live',model=model,notice='AI-generated draft. Human review is required before production.')
    return doc
