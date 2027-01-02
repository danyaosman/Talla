# Talla product requirements

## Studio onboarding review

The Studio includes optional, dismissible [floating guidance](studio-onboarding/README.md) for first use, conversation examples, outfit edits, try-on and the shopping bag. This frontend-only exception to the Stage 3 freeze was approved for deployment.

## Current shopping milestone

The championship Studio uses the 59-product catalogue with 245 stored sandbox variants. Shopping targets a founder-approved Shopify development store. Only the authenticated user can confirm a sandbox order. My Style & Profile now includes Style DNA, My Fit, confirmed Style Memory and Account & Privacy. Stage 3 implements explicit private outfit and preview saves in My Looks, separate downloads and deletion under Privacy & Data. Wardrobe editing remains deferred. The original multi-retailer vision below remains a future goal. See [Shopify setup and acceptance](SHOPIFY_INTEGRATION.md).


## Championship scope approved 26 December 2026

Use the [decision record](DECISIONS.md) and [13-day roadmap](ROADMAP.md) for delivery. The original brief below preserves long-term goals and historical instructions. Its agent count, page list, catalog size, sprint priorities, provider examples and schedule do not override this section. Implementation awaits final approval.

| Primary product page | Required experience |
|---|---|
| Personal Styling Studio | Gemini Live voice and camera, assistant controls, interruption, text fallback, current-session transcript, real product cards, coordinated recommendations, revision comparison, refinement, virtual try-on, sandbox cart and approval, actual agent activity. Keep features embedded in tabs, drawers or dialogs. |
| My Style & Profile | Editable user preferences, sizes, style, colors, coverage, fit, budget, optional body reference photo, minimal owned-item inventory, privacy, consent and deletion controls. |

Authentication may be a separate entry flow. No other primary pages. Support English and AED. Users can get styling advice without uploading a body photograph.

Google ADK coordinates exactly two model-backed agents, the Live Personal Stylist and AI Style Director. Deterministic Python tools enforce ownership, constraints, retrieval and approvals. Start with exactly 20 rights-verified products. Require confirmation before using a camera-identified item. Preserve structured requests, relevant context and outfit revisions through reconnects. Render separately with explicit consent, configurable limits and at most one user-requested regeneration. Invalidate approval when prices or variants change. Checkout is sandbox only. Use labeled mocks for development.

All features beyond this boundary are post-championship candidates, including advanced wardrobe management, Arabic, weather, subscriptions and real purchasing. Mandatory privacy and authorization controls remain in scope.

---

# Historical founder brief and long-term product vision

The following original assignment is retained for reference.

# Role and responsibilities

Act as a senior AI systems architect, full-stack software engineer, product designer and technical lead with expertise in:

- Agentic AI and multi-agent systems
- Real-time multimodal AI applications
- Google Agent Development Kit (ADK)
- Gemini Live API
- OpenAI APIs
- Generative image editing
- Recommendation systems
- Fashion technology and e-commerce
- Cloud-native application architecture
- Subscription-based SaaS platforms

You are assisting a technical founder in developing a functional AI startup prototype within 13 days for the Create AI Agents Championship in Dubai.

The objective is not to create a simple chatbot or a static fashion recommendation website. The objective is to create a functional, intelligent, multimodal, agentic personal styling platform that can understand users, make decisions, coordinate specialized agents, retrieve real-world information, generate personalized visual content and perform authorized actions.

# 1. Product overview

## Product vision

Build a subscription-based AI personal fashion and styling assistant that users can interact with through a natural video and audio call directly from a web application.

The assistant should provide an experience comparable to speaking with a professional personal stylist who understands the user's appearance, wardrobe, preferences, lifestyle, budget and upcoming occasions.

The platform should combine:

- Real-time multimodal conversation
- Personalized fashion recommendations
- Visual understanding
- Digital wardrobe management
- Real-world product discovery
- AI-generated virtual try-on
- Intelligent shopping assistance
- Persistent user personalization
- Autonomous multi-agent workflows

The application should initially target consumers in Dubai, the UAE and the wider GCC region, while remaining architecturally suitable for international expansion.

The product name has not been finalized. Use a configurable temporary project name and avoid hard-coding branding throughout the application.

## Problem statement

Consumers frequently experience difficulty deciding what to wear, coordinating existing clothing, finding suitable products, understanding how online clothing might look on them and navigating multiple retailers.

Traditional personal styling services are expensive and inaccessible to many consumers.

Existing online shopping platforms primarily recommend individual products rather than complete personalized outfits.

The proposed platform addresses these problems by combining personal styling, wardrobe intelligence, virtual visualization and shopping into one conversational agentic experience.

# 2. Product objectives

The application should achieve the following objectives:

1. Make personalized fashion advice accessible and affordable.
2. Reduce the time users spend deciding what to wear.
3. Recommend complete, coordinated outfits rather than isolated products.
4. Understand individual preferences through natural conversation.
5. Adapt recommendations to the user's occasion, environment, budget and preferred fit.
6. Allow users to visualize selected clothing on themselves before purchasing.
7. Recommend real products that can actually be purchased.
8. Encourage users to reuse clothing they already own.
9. Reduce unnecessary purchases and improve wardrobe utilization.
10. Simplify the shopping process through agent-assisted checkout.
11. Create a recurring-use product suitable for a subscription business model.
12. Demonstrate meaningful autonomous agent behavior for the championship.
13. Establish a scalable technical foundation for a commercial startup.

# 3. Target users

Initial target users include:

- Individuals who struggle to coordinate outfits.
- Professionals who need daily styling assistance.
- Consumers preparing for weddings, meetings, dinners and social events.
- Fashion-conscious online shoppers.
- Consumers interested in modest fashion.
- Individuals who want to make better use of their existing wardrobe.
- Users who want personalized recommendations without hiring a human stylist.

The initial MVP should support English and aim to support Arabic, including natural conversational Arabic where model capabilities allow.

The architecture must support future localization, right-to-left layouts, multiple currencies and regional product catalogs.

# 4. Core user experience

The primary user journey should be as follows.

## Stage 1: Account creation and onboarding

The user creates an account and optionally provides:

- Preferred language
- Country and city
- Preferred currency
- Clothing sizes
- Favorite colors
- Preferred fashion styles
- Preferred clothing fit
- Coverage and modesty preferences
- Typical shopping budget
- Favorite brands
- Clothing categories they avoid
- Optional full-body reference photograph
- Optional self-reported measurements

Users must be able to skip optional information and update their preferences later.

The application should not require a body photograph for general styling recommendations.

## Stage 2: Start a live styling session

The user opens the Personal Styling Studio and starts a video call with the AI stylist.

The user should be able to:

- Enable or disable their camera.
- Enable or disable their microphone.
- Speak naturally to the assistant.
- Interrupt the assistant while it is speaking.
- Show clothing or accessories through the camera.
- Ask questions about their current outfit.
- Describe an upcoming occasion.
- Request personalized styling recommendations.
- Communicate through text if audio is unavailable.
- End the session at any time.

The assistant should respond using natural spoken audio.

The MVP does not require a photorealistic animated AI avatar. An elegant assistant interface with a voice activity indicator is sufficient.

## Stage 3: Understand the styling request

The assistant should understand requests such as:

- What should I wear today?
- Find me an elegant outfit for a wedding.
- I have a business meeting tomorrow.
- Create an outfit using these trousers.
- Find something modest under 500 AED.
- I want an outfit suitable for hot weather.
- I do not want to buy anything new.
- Make this outfit more formal.
- Replace the shoes with something comfortable.
- Show me how this outfit would look on me.

The assistant should extract structured information from the conversation, including:

- User intent
- Occasion
- Date and time
- Location
- Weather context
- Dress code
- Budget
- Preferred styles
- Color preferences
- Coverage requirements
- Fit preferences
- Existing clothing items
- Excluded clothing items
- Shopping preferences
- Relevant sizes

Distinguish hard constraints from flexible preferences.

Ask concise clarification questions only when necessary.

Do not repeatedly ask for information that is already available in the user profile or current session.

## Stage 4: Generate personalized outfits

The agent system should:

1. Retrieve the user's preferences.
2. Retrieve relevant owned clothing.
3. Retrieve relevant weather information when appropriate.
4. Search real clothing products.
5. Filter unavailable or unsuitable products.
6. Construct coordinated outfit candidates.
7. Validate the outfits against the user's constraints.
8. Replan when an outfit violates a constraint.
9. Present the best one to three outfit options.
10. Explain the styling choices through natural spoken language.

Every outfit should contain structured references to its clothing items.

The interface should display:

- Outfit name
- Styling explanation
- Individual clothing items
- Product photographs
- Product names
- Brands
- Retailers
- Available sizes
- Individual prices
- Total purchase cost
- Owned versus new clothing indicators
- Availability information
- Product links

The application must not fabricate product identifiers, prices, stock availability or merchant information.

## Stage 5: Conversational outfit refinement

The user should be able to modify an outfit through natural conversation.

Examples:

- Keep everything but change the top.
- Make it cheaper.
- I want something less fitted.
- Replace the trousers with a skirt.
- Use the handbag I showed you earlier.
- Find a different color.
- Make it more appropriate for a formal event.

The system must preserve all previous constraints unless the user explicitly changes them.

Outfits should be versioned so that modifications do not destroy previous recommendations.

## Stage 6: Virtual try-on

The user should be able to request a generated image showing themselves wearing the selected outfit.

The system should:

1. Retrieve an authorized user reference photograph.
2. Retrieve the actual selected garment reference images.
3. Prepare a structured image-generation request.
4. Generate a photorealistic outfit visualization.
5. Preserve the user's facial appearance and natural body proportions as accurately as possible.
6. Preserve recognizable garment colors, patterns, cuts and design details.
7. Display the generated visualization in the application.
8. Allow the user to regenerate or modify the outfit.
9. Optionally save the visualization.

Use Nano Banana 3 as the primary image-generation candidate, subject to feasibility testing.

Design the image-generation service so that OpenAI GPT Image or a specialized virtual try-on provider can be added later without changing the application workflow.

The generated image must be clearly labeled as an AI visualization, not an accurate guarantee of clothing size, fit or physical appearance.

Do not intentionally modify the user's body shape, facial identity or skin tone.

The user must explicitly consent to sending personal photographs to external image-processing providers.

## Stage 7: Shopping assistance

When a user requests to purchase an outfit, the Shopping Agent should:

1. Identify which items need to be purchased.
2. Exclude clothing the user already owns.
3. Retrieve appropriate product variants.
4. Verify prices and availability.
5. Create a shopping cart.
6. Calculate the total cost.
7. Present the selected items, sizes, merchants and final price.
8. Request explicit user approval.
9. Initiate authorized merchant checkout.
10. Retrieve order confirmation where supported.
11. Save the confirmed order record.

No purchase may be executed without explicit approval of the final transaction.

The championship MVP may use a Shopify development store, authorized merchant checkout links or clearly labeled sandbox transactions.

Do not represent simulated orders as real purchases.

Future versions should support authorized purchasing across multiple retailers.

# 5. Digital wardrobe requirements

The digital wardrobe should allow users to create a persistent inventory of clothing they already own.

Users should be able to:

- Upload clothing photographs.
- Capture clothing through their camera.
- Add clothing manually.
- Review AI-extracted clothing attributes.
- Edit clothing descriptions.
- Remove wardrobe items.
- Filter by category, color, season and style.
- View previously generated outfits.
- Request recommendations using owned clothing.

Use a multimodal vision model to extract visible clothing attributes, including:

- Category and subcategory
- Primary and secondary colors
- Pattern
- Estimated fabric characteristics
- Style
- Silhouette
- Sleeve length
- Clothing length
- Suitable occasions
- Seasonal suitability

Uncertain attributes should be marked as estimates.

Support three styling modes:

1. Wardrobe-only mode: recommend outfits exclusively from owned clothing.
2. Complete-my-outfit mode: combine owned clothing with new products.
3. Shopping mode: recommend new purchasable outfits.

The wardrobe should create long-term product value and encourage recurring daily usage.

# 6. Personalization and memory

The application should maintain structured, persistent user preferences.

The assistant should remember explicitly provided information such as:

- Favorite colors
- Preferred clothing styles
- Typical budget
- Clothing sizes
- Favorite brands
- Preferred silhouettes
- Modesty preferences
- Disliked clothing categories
- Saved outfits
- Owned clothing
- Previous explicit outfit feedback

Distinguish between:

- Temporary session context
- Long-term user preferences
- Current outfit state
- Wardrobe records
- Shopping history

Do not store every conversation as permanent memory.

Users must be able to review, edit and delete their saved preferences and photographs.

Avoid making unsupported assumptions about users based on appearance, nationality, gender, religion or body characteristics.

# 7. Agentic AI architecture

Use a modular multi-agent architecture inspired by enterprise fashion AI demonstrations involving live multimodal assistants, parallel specialist agents, product retrieval, image generation and persistent customer records.

The architecture should demonstrate genuine agentic behavior through:

- Goal interpretation
- Tool selection
- Specialized task delegation
- Parallel execution
- Structured information retrieval
- Constraint validation
- Conditional routing
- Bounded replanning
- Persistent state
- Human approval for consequential actions

Use Google ADK as the initial agent orchestration framework.

Keep model providers configurable. Do not assume all agents must use Gemini models.

Use deterministic Python services instead of unnecessary LLM calls for calculations, database retrieval, authorization and validation.

## Agent 1: Live Stylist Agent

Responsibilities:

- Maintain natural real-time audio conversation.
- Interpret camera input.
- Understand user requests.
- Ask clarification questions.
- Delegate specialized tasks.
- Present results through spoken language.
- Maintain conversational continuity.
- Handle interruptions and changing requirements.

Primary model candidate: Gemini Live.

Potential alternative: OpenAI Realtime API, subject to equivalent multimodal capability testing.

## Agent 2: Intent Analyst

Responsibilities:

- Convert natural language into a structured styling request.
- Identify hard constraints and flexible preferences.
- Detect missing essential information.
- Determine the required workflow.
- Distinguish outfit creation, modification, wardrobe management, virtual try-on and shopping intents.

Use a cost-efficient model with reliable structured output.

## Agent 3: Wardrobe and Personalization Agent

Responsibilities:

- Retrieve user preferences.
- Retrieve owned clothing.
- Identify compatible wardrobe items.
- Retrieve relevant previous outfits.
- Process explicitly requested preference updates.
- Analyze clothing images when required.

Use database tools for retrieval and multimodal models only when visual analysis is necessary.

## Agent 4: Product Discovery Agent

Responsibilities:

- Search authorized product catalogs.
- Retrieve real product identifiers.
- Filter products by price, size, category, availability and user preferences.
- Return relevant product candidates.
- Verify current merchant information where supported.

The agent must never fabricate product data.

## Agent 5: Style Director Agent

Responsibilities:

- Coordinate clothing items into complete outfits.
- Apply fashion principles and color harmony.
- Consider occasion, weather, coverage and preferred fit.
- Combine owned clothing and new products.
- Produce alternative outfit options.
- Modify outfits based on user feedback.
- Explain styling decisions.

The agent may only select products returned by authorized catalog tools.

## Agent 6: Visual Styling Agent

Responsibilities:

- Retrieve the selected outfit and authorized reference photograph.
- Prepare garment reference images.
- Generate personalized outfit visualizations.
- Optionally evaluate garment fidelity.
- Manage image-generation failures and bounded retries.
- Return generated images to the studio interface.

Primary model candidate: Nano Banana 3.

## Agent 7: Shopping Agent

Responsibilities:

- Prepare shopping carts.
- Retrieve and verify product variants.
- Check inventory and prices.
- Calculate purchase totals through deterministic services.
- Request transaction approval.
- Initiate supported checkout.
- Retrieve confirmed order status.

The agent must not independently bypass purchase authorization.

# 8. Agent orchestration workflow

Implement the following primary workflow:

1. Live Stylist receives a user request.
2. Intent Analyst produces a structured styling request.
3. The orchestrator checks whether clarification is required.
4. If clarification is required, return a question to the Live Stylist.
5. Otherwise, execute independent retrieval tasks in parallel:
   - Wardrobe and personalization retrieval
   - Product discovery
   - Weather and environmental context
6. Synchronize the retrieval outputs.
7. Style Director constructs outfit candidates.
8. Deterministic validation checks:
   - Valid product identifiers
   - Budget
   - Size availability
   - Product availability
   - Explicit exclusions
   - Required clothing categories
   - Coverage requirements
9. If validation fails, perform bounded replanning.
10. If validation succeeds, return the outfit to the Live Stylist and frontend.
11. Route subsequent requests to outfit refinement, virtual try-on, saving or shopping workflows.

Limit automatic replanning to a configurable maximum of two retries.

Prevent infinite loops and uncontrolled model calls.

Independent agents should write to separate state keys. The orchestrator should manage synchronization and prevent conflicting state updates.

Do not run all agents for every user request.

For example, a simple question about color coordination should not trigger product search, image generation or checkout.

# 9. Agent observability

The application should include a collapsible Agent Activity dashboard inspired by the enterprise fashion AI demonstration.

Display actual execution information, including:

- Active agent
- Agent status
- Completed agents
- Execution duration
- Tools called
- Number of products retrieved
- Validation results
- Replanning attempts
- Image-generation status
- Errors and retries

Emit structured events such as:

- session.started
- agent.started
- agent.completed
- agent.failed
- tool.started
- tool.completed
- outfit.ready
- outfit.updated
- validation.failed
- tryon.started
- tryon.completed
- tryon.failed
- cart.ready
- purchase.approval_required
- checkout.created
- order.confirmed

Do not expose private model reasoning.

Do not fabricate execution events or display simulated success as actual success.

The dashboard should demonstrate genuine multi-agent execution to championship judges.

# 10. Real clothing catalog

The MVP must recommend real clothing products rather than AI-invented items.

Begin with approximately 50–100 verified products from authorized sources.

Support:

- Dresses
- Abayas and modest clothing
- Tops and blouses
- Trousers
- Skirts
- Outerwear
- Shoes
- Handbags
- Accessories

Each product record should include:

- Internal product ID
- Merchant product ID
- Product name
- Brand
- Retailer
- Category
- Subcategory
- Description
- Price
- Currency
- Available sizes
- Available colors
- Product variants
- Image references
- Product URL
- Style tags
- Occasion tags
- Coverage attributes
- Fit attributes
- Availability status
- Data source
- Last verification timestamp

Create a CSV or JSON catalog import pipeline.

Design a merchant-provider interface that supports future retailer APIs, affiliate product feeds and Shopify integrations.

Do not depend on unauthorized scraping or bypass retailer access restrictions.

Clearly distinguish verified live inventory from previously collected catalog information.

# 11. Recommendation engine

Use a hybrid recommendation architecture.

Stage 1: Deterministic filtering based on hard constraints.

Stage 2: Personalized candidate ranking based on:

- User preference compatibility
- Occasion suitability
- Color coordination
- Preferred fit
- Weather suitability
- Budget efficiency
- Compatibility with owned clothing

Stage 3: LLM-based outfit composition using shortlisted product identifiers.

Stage 4: Deterministic outfit validation.

Stage 5: Bounded replanning when necessary.

Keep the ranking weights configurable.

Do not train a custom recommendation model during the championship sprint.

Design the system so that future user feedback and interaction data can support more advanced recommendation models.

# 12. Subscription business model

The application is intended to operate as a subscription-based SaaS platform.

Implement configurable free and premium plans.

Initial pricing hypotheses:

Free plan:

- Limited live styling minutes
- Limited virtual try-on generations
- Limited wardrobe capacity
- Limited saved outfits

Premium plan:

- Expanded live styling allowance
- Expanded virtual try-on allowance
- Larger wardrobe capacity
- Persistent personalization
- Saved outfits
- Shopping assistance

Use AED 49 per month as an initial premium pricing hypothesis, not a finalized commercial price.

Implement server-side subscription entitlements and usage tracking.

Track:

- Live conversation duration
- Image-generation requests
- Model usage
- Wardrobe item count
- Subscription status
- Billing period
- Estimated AI inference cost

Use Stripe test mode where feasible.

Keep subscription billing separate from clothing purchases.

Do not store raw payment card details.

# 13. Frontend requirements

Use:

- Next.js
- TypeScript
- Tailwind CSS
- shadcn/ui
- Framer Motion where appropriate

Create a premium, modern fashion-oriented visual identity.

Suggested design direction:

- Warm ivory backgrounds
- Espresso text
- Muted burgundy accents
- Champagne secondary colors
- Editorial typography
- Elegant spacing
- Minimal visual clutter
- Subtle animations

The design should resemble a premium personal fashion concierge rather than a generic AI chatbot.

Required pages:

1. Landing page
2. Authentication
3. User onboarding
4. Personal dashboard
5. Live Styling Studio
6. Digital wardrobe
7. Saved outfits
8. Virtual fitting room
9. Shopping cart and purchase approval
10. Subscription and billing
11. Profile and privacy settings

The Live Styling Studio is the primary interface.

It should include:

- User camera preview
- AI assistant voice activity indicator
- Microphone controls
- Camera controls
- End-call control
- Live captions
- Optional text input
- Recommended outfit cards
- Real product cards
- Outfit total price
- Virtual try-on preview
- Outfit modification controls
- Shopping actions
- Agent Activity dashboard
- Loading, error and retry states

Ensure responsive desktop and mobile browser layouts.

# 14. Backend architecture

Use Python 3.12 and FastAPI.

Implement a modular monolith rather than independent microservices.

Separate the backend into:

- API routes
- Authentication
- Live session management
- Agent definitions
- Agent workflows
- Model providers
- Business tools
- Recommendation services
- Image-generation services
- Shopping services
- Billing services
- Data repositories
- Validation
- Observability
- Background jobs

Use Pydantic for structured inputs, outputs and validation.

Use asynchronous execution for external API calls and long-running AI operations.

Define explicit timeout, cancellation, retry and error-handling policies.

Avoid blocking the live audio pipeline during product searches or image generation.

# 15. Real-time communication

Implement a backend LiveBridge or use an equivalent supported ADK live-streaming integration.

The communication layer should connect the browser to the selected live multimodal model.

Support:

- Microphone audio streaming
- Camera frame streaming
- Assistant audio playback
- Conversation transcription
- Natural interruptions
- Tool calling
- Session state
- Connection recovery
- Session cancellation
- Structured application events

Use WebSocket communication where appropriate.

Begin with approximately one JPEG camera frame per second and the selected model's supported audio format.

Verify current model-specific audio and video requirements against official documentation.

Do not unnecessarily stream high-frame-rate video.

Implement push-to-talk and captured camera-frame fallback modes.

Keep permanent API credentials on the backend.

# 16. Model-provider abstraction

The development environment and application runtime models are independent.

The project may be developed using OpenAI Codex, Google Antigravity or another coding assistant.

The application must support configurable model providers.

Define separate interfaces for:

- Live multimodal conversation
- Structured reasoning
- Visual understanding
- Image generation
- Transcription

Use environment-based configuration for model identifiers.

Example configuration categories:

LIVE_PROVIDER
LIVE_MODEL
REASONING_PROVIDER
REASONING_MODEL
VISION_PROVIDER
VISION_MODEL
IMAGE_PROVIDER
IMAGE_MODEL

Initial provider preferences:

- Live conversation: Gemini Live
- Agent reasoning: cost-efficient Gemini or OpenAI model
- Visual understanding: Gemini or OpenAI vision-capable model
- Virtual try-on: Nano Banana 3
- Alternative image generation: OpenAI GPT Image

Use Google ADK's supported model integrations or a compatible model adapter where necessary.

Do not implement every provider immediately.

Implement one working provider per required capability and document how additional providers can be introduced.

Verify all model identifiers, SDK versions, API capabilities and regional availability using current official documentation.

Do not assume model names shown in conference demonstrations are publicly available.

# 17. Development and cost-control requirements

The founder has a limited development budget and a 13-day deadline.

Avoid unnecessary paid subscriptions and unnecessary model calls.

Implement:

- Mock model providers for local development
- Recorded test fixtures using authorized or synthetic data
- Configurable model usage limits
- Per-session usage tracking
- Per-user usage tracking
- Maximum workflow execution time
- Maximum tool calls
- Maximum generation retries
- Rate limiting
- Cached product and context retrieval
- Structured model outputs
- Small model usage for simple tasks

Use live paid API calls primarily for feasibility testing, integration testing and final end-to-end validation.

Do not consume image-generation credits during routine frontend development.

Create separate development, test and production configurations.

Never use consumer ChatGPT or Gemini account sessions as an unofficial application API.

# 18. Database and storage

Use Firebase Authentication, Firestore and Google Cloud Storage initially.

Suggested data entities:

- Users
- Style profiles
- User preferences
- User photographs
- Wardrobe items
- Products
- Product variants
- Outfits
- Outfit versions
- Styling sessions
- Agent execution records
- Virtual try-on jobs
- Shopping carts
- Purchase approvals
- Orders
- Subscriptions
- Usage records

Store images in private object storage rather than directly in Firestore.

Define user ownership and access rules for every private resource.

Use temporary signed URLs or authenticated image access.

Persist essential session state outside the running application container.

Define appropriate indexes and query patterns.

Avoid introducing a vector database unless a demonstrated retrieval requirement justifies it.

# 19. Deployment and infrastructure

Use:

- GitHub for version control
- Google Cloud Run for backend deployment
- Vercel or an equivalent platform for frontend deployment
- Firebase Authentication
- Firestore
- Google Cloud Storage
- Secret Manager
- Cloud Logging
- Cloud Trace where useful

Provide Docker configuration for reproducible backend deployment.

Use least-privilege service accounts.

Separate development and production secrets.

Support WebSocket reconnection and Cloud Run request timeouts.

Use durable background job infrastructure for tasks that must survive process termination.

Deploy a minimal application early in the sprint to identify infrastructure problems before the final deadline.

# 20. Privacy, security and responsible AI

The application processes personal photographs, live audio, camera input, clothing preferences and potentially purchase information.

Privacy and security must be treated as core product requirements.

Implement:

- Explicit camera and microphone permissions
- Explicit photo-processing consent
- Authenticated API access
- User-specific data isolation
- Private image storage
- Photograph deletion
- Account deletion
- Secure credential management
- Input validation
- Rate limiting
- File type and size validation
- Safe external URL retrieval
- Protection against prompt injection from product descriptions
- Purchase authorization
- Duplicate transaction prevention
- Verified payment webhooks
- Appropriate logging without sensitive personal content

Do not store raw video or audio recordings by default.

Do not send real personal photographs to providers until their data handling and retention terms have been reviewed.

Do not use personal photographs for unrelated purposes.

Do not provide body-shaming advice or alter a person's body to imply that their natural appearance is undesirable.

Clearly disclose AI-generated visualizations and their limitations.

All purchase approval must be enforced by backend authorization logic rather than relying solely on agent instructions.

# 21. Non-functional requirements

The application should prioritize:

- Reliability
- Low conversational latency
- Modular architecture
- Maintainability
- Cost efficiency
- Secure handling of personal information
- Graceful failure recovery
- Responsive design
- Accessibility
- Observability
- Reproducibility

Initial engineering targets:

- 100% valid product references in evaluation cases
- 100% hard budget compliance in evaluation cases
- Zero unauthorized purchases
- At least 90% successful styling requests
- At least 90% successful outfit modifications
- Acceptable virtual try-on fidelity in at least 80% of the initial evaluation cases
- First spoken response ideally within three seconds
- Outfit recommendations ideally within ten seconds
- Image generation ideally within thirty seconds

Treat these as proposed targets rather than guaranteed provider performance.

Measure actual results.

# 22. Testing requirements

Use Pytest for backend testing and Playwright for browser testing.

Create an agent evaluation dataset containing:

- Normal styling requests
- Ambiguous requests
- Missing information
- Budget constraints
- Modest fashion requests
- Weather-related requests
- Wardrobe-only requests
- Outfit modifications
- Unavailable products
- Invalid product identifiers
- Arabic requests
- Image-generation failures
- Camera permission failures
- WebSocket disconnections
- Purchase cancellation
- Changed prices
- Duplicate checkout requests
- Subscription limit violations

Use mock providers for automated tests wherever possible.

Real API tests must be explicitly enabled.

Report actual test outcomes.

# 23. MVP prioritization

P0: Essential championship functionality

- User authentication
- Basic user profile
- Live audio and camera conversation
- Structured styling requests
- Real product catalog
- Multi-agent styling workflow
- Personalized outfit recommendations
- Budget and constraint validation
- Conversational outfit modification
- Personalized virtual try-on
- Agent execution dashboard
- Shopping cart and approved checkout
- Deployed web application

P1: Important if time permits

- Digital wardrobe
- Persistent preference memory
- Saved outfits
- Arabic conversation
- Weather-aware recommendations
- Subscription entitlements
- Stripe test integration
- Enhanced image verification

P2: Post-championship functionality

- Multiple retailer autonomous purchasing
- Animated AI avatars
- Runway video generation
- Makeup recommendations
- Hairstyle recommendations
- Advanced fashion knowledge retrieval
- Custom-trained recommendation models
- Exact clothing measurement prediction
- Mobile applications
- Social fashion features
- Retailer partnerships
- Enterprise white-label services

Do not allow P2 features to delay the MVP.

# 24. Development schedule

Create a detailed implementation roadmap based on the following milestones:

Day 1: Technical feasibility, model access and architecture.

Day 2: Frontend design, authentication and infrastructure.

Day 3: Product catalog and Product Discovery Agent.

Day 4: Intent Analyst, Style Director and multi-agent orchestration.

Day 5: Live audio, camera and Gemini Live integration.

Day 6: Live studio integration, conversational refinement and agent dashboard.

Day 7: Nano Banana virtual try-on integration.

Day 8: Digital wardrobe and persistent personalization.

Day 9: Shopping Agent and authorized checkout.

Day 10: Subscription features and usage tracking.

Day 11: User testing, security testing and design polish.

Day 12: Final deployment, pitch deck and demonstration recording.

Day 13: Regression testing and championship submission preparation.

Assume approximately eight focused development hours per day.

Identify critical dependencies, fallback options and daily acceptance criteria.

# 25. Championship demonstration scenario

Design the system around one reliable end-to-end demonstration.

A user starts a live video call and says:

"I have a dinner in Dubai tonight. I want something elegant and modest under 500 AED. I already own this handbag."

The user shows a handbag to the camera.

The assistant should:

1. Understand the spoken request.
2. Identify the visible handbag.
3. Retrieve relevant user preferences.
4. Retrieve contextual information.
5. Search real clothing products.
6. Coordinate an outfit.
7. Verify the budget and product constraints.
8. Display the selected products.
9. Explain the recommendation through audio.
10. Generate a virtual try-on using an authorized photograph.
11. Modify an item when requested.
12. Prepare a shopping cart.
13. Request explicit purchase approval.
14. Initiate a clearly labeled authorized or sandbox checkout.

The Agent Activity dashboard should show actual specialized agent execution throughout the process.

The demonstration should emphasize genuine autonomy, multimodality, personalization, real-world grounding and responsible action execution.

# 26. Required project documentation

Create the following architecture documents:

- README.md: project overview and development setup.
- AGENTS.md: concise instructions for coding agents.
- docs/PRD.md: complete product requirements.
- docs/ARCHITECTURE.md: technical architecture and system diagrams.
- docs/AGENT_CONTRACTS.md: agent responsibilities, tools, inputs and outputs.
- docs/API_CONTRACTS.md: REST endpoints and WebSocket event definitions.
- docs/DATA_MODEL.md: Firestore collections and access patterns.
- docs/MODEL_PROVIDERS.md: provider configuration and compatibility.
- docs/SECURITY.md: privacy, authorization and security requirements.
- docs/TEST_PLAN.md: automated tests and agent evaluation cases.
- docs/ROADMAP.md: detailed 13-day development schedule.
- docs/DECISIONS.md: architecture decision records.
- docs/DEMO.md: championship demonstration scenario.
- docs/COST_MODEL.md: estimated and measured model usage costs.

Keep AGENTS.md concise and reference detailed documentation rather than duplicating it.

# 27. Coding standards and collaboration rules

Follow these rules throughout development:

- Use modular and maintainable code.
- Use strict TypeScript types.
- Use Python type annotations.
- Use Pydantic validation.
- Separate business logic from model prompts.
- Keep provider-specific code isolated.
- Use dependency injection where useful.
- Never hard-code secrets.
- Never silently replace real functionality with mock data.
- Clearly label development-only mock providers.
- Write tests for critical business logic.
- Document architectural decisions.
- Use small, reviewable Git commits.
- Do not allow parallel coding agents to edit the same files simultaneously.
- Do not change shared contracts without documenting the change.
- Do not introduce unnecessary dependencies or infrastructure.
- Prefer reliable implementation over excessive architectural complexity.
- Verify official SDK documentation before using unfamiliar APIs.
- Do not invent model identifiers, library methods or API capabilities.

# 28. Your immediate assignment

For this first task, act only as the software architect and technical lead.

Do not implement the complete application yet.

Perform the following:

1. Inspect the current project directory and development environment.
2. Review all product requirements.
3. Identify technical dependencies and feasibility risks.
4. Verify relevant official documentation.
5. Recommend a final MVP scope.
6. Propose a detailed system architecture.
7. Create Mermaid diagrams for the system and agent workflows.
8. Define agent inputs, outputs, tools and shared state.
9. Define REST and WebSocket contracts.
10. Design the Firestore data model.
11. Define the model-provider abstraction.
12. Propose the repository structure.
13. Create the required architecture documentation files.
14. Create a detailed 13-day implementation plan.
15. Define daily acceptance criteria.
16. Identify tasks suitable for parallel coding agents.
17. Propose a realistic testing and cost-control strategy.
18. Identify external accounts, credentials and services that must be configured manually.
19. List unresolved assumptions and decisions requiring founder approval.

Do not purchase services, enable paid billing, deploy resources, execute external transactions or make irreversible changes without explicit authorization.

Do not begin major feature implementation until the architecture has been reviewed.

At the end, provide:

- Architecture summary
- Files created
- Recommended technical stack
- Major architectural decisions
- Dependencies and blockers
- Estimated development workload
- Critical-path tasks
- Immediate next steps
- Questions requiring founder approval

Wait for architecture approval before proceeding to implementation.
