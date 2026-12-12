# MANIFEST — The Oracle Crystal

*An AI-powered interactive manifestation ritual*

**Designer & Developer:** Ziqiao Gao  
**Course:** Developing and Designing Interactive Devices Fall 2026  
**Project Type:** Individual Project

https://drive.google.com/file/d/1-2nF-2mMD9Pduu3csfisHONQ0oF6YCcV/view?usp=sharing

---

## 1. Project Overview

### 1.1 Introduction
MANIFEST — The Oracle Crystal is an AI-powered interactive device that transforms the act of making a wish into a physical and multisensory ritual. 

The device takes the form of a crystal cluster with a removable central crystal and four colored tokens representing different aspects of life: Love & Connection, Career & Success, Peace & Happiness, and Growth & Confidence.

Through a series of physical interactions, users are guided to offer a token, hold the crystal, focus on their intentions, and receive an AI-generated blessing at the end of the experience.

## 2. Project Plan

### 2.1 Project Timeline
This is an individual project completed by me. I am responsible for all aspects of the project, including concept development, interaction design, hardware integration, software development, 3D modeling, physical fabrication, user testing, and documentation.


November 9

Initial concept development and exploration of potential interactive devices.

November 11–15

Explore interaction mechanisms, sensors, and technical feasibility.

November 16–18

Refine the project concept and experiment with hardware components.

November 19–30

Develop the core interaction, test coin recognition, and explore AI-generated responses.

December 1–4

Demonstrate core technical functionality, refine the physical design, and begin fabrication.

December 5–7

Assemble the device, integrate hardware and software, and prepare for the final demonstration.

December 8–13

Document user testing, evaluate feedback, refine the project, and organize technical files.

December 14

Submit final documentation, code, design files, and video through GitHub.


### 2.2 Hardware and Materials
**Hardware:**

Raspberry Pi

APDS9960 color and proximity sensor

VCNL4040 distance sensor

OLED Display 

Speaker

Connecting cables and power supply

**Physical Materials:**

3D-printed crystal enclosure

3D-printed base for housing electronic components

Four distinguishable coins representing different intention categories

Assembly and mounting materials


### 2.3 Fall-back Plan
The primary goal is to ensure that a physical coin interaction reliably triggers a meaningful digital response. If certain components become difficult to implement within the available time, I will simplify the design while preserving this core interaction.

AI-generated responses: If real-time AI generation is too slow or unstable, use a collection of predefined messages associated with each intention category.

System integration: If additional features cannot be completed, prioritize reliable sensor input, intention recognition, and message output.

These alternatives would allow the project to maintain its central concept and provide a functional interactive experience even if some planned features cannot be fully implemented.

## 3. Design Process

### 3.1 Initial Concept Exploration

Before settling on the final design of MANIFEST, I explored several concepts involving tangible interaction, responsive physical objects, and emotional engagement. Throughout this exploration, I was particularly interested in creating an experience that felt different from interacting with a conventional screen-based interface.

**Concept 1:**
My initial idea was to create an interactive mechanical plant that could sense human presence and respond through physical movement. I explored different interaction possibilities, including a flower that blooms in response to human gestures and a plant that closes or retracts when someone attempts to touch it. I was interested in giving a physical object a sense of personality through sensors and mechanical movement. Although I found the physical movement interesting, I became concerned about the complexity of the mechanical structure and the reliability of the moving components. I decided to explore an alternative concept that could offer a more meaningful interaction without relying heavily on mechanical movement.

**Concept 2:**
My second concept was inspired by the traditional ritual of throwing coins into a wishing fountain. Instead of simply making a wish, users would receive an AI-generated response after offering a physical token. I initially designed four different tokens representing different categories of personal aspirations: Career & Success, Love & Connection, Growth & Confidence, and Peace & Happiness.  I explored using a color sensor to distinguish between tokens and trigger an AI-generated message corresponding to the selected category. This concept shifted my focus from mechanical movement toward symbolic physical interaction. However, I wanted to develop the experience further so that it would feel like a meaningful ritual rather than simply inserting a token and receiving a message.


### 3.2 Final Concept 
The final concept emerged from combining the wishing fountain interaction with the symbolic meaning and visual appearance of crystals. I was drawn to crystals because of their associations with manifestation, healing, spirituality, and personal intentions. Rather than treating the crystal as a decorative enclosure, I wanted the physical object itself to become part of the interaction. This led me to explore interactions involving picking up the crystal, holding it, and returning it to its original position. I also began considering how voice guidance, ambient music, sound effects, and AI-generated blessings could work together to create a more immersive experience.

<img width="1017" height="1017" alt="image" src="https://github.com/user-attachments/assets/9314d8a6-b9d9-46f6-b736-e4052f0432c6" />
This early 3D concept explores the overall appearance of MANIFEST. I wanted the device to resemble a natural crystal cluster. The design integrates a display opening into the central crystal and a token slot into the right crystal. Smaller decorative crystals and a geometric rock-like base help create a cohesive appearance while concealing the electronic components.

## 4. Final Design Develpment

The development of MANIFEST involved multiple iterations of interaction design, physical structure, sensor integration, and fabrication. Throughout the process, I continuously adjusted the design based on technical feasibility and the intended user experience.

### 4.1 Interaction Evolution

Initially, users could choose what they wanted to manifest by selecting one of four colored tokens. I experimented with the APDS9960 color sensor to identify the color of each token and generate a corresponding AI response.
<img width="958" height="1704" alt="image" src="https://github.com/user-attachments/assets/15db80f1-92a2-498c-b14b-2baa4ec57f9b" />
Here is a picture where I'm testing the distance of sensor where it can caputre the color. However, color detection was not sufficiently reliable when tokens passed the sensor quickly. The interaction also felt more like a conventional input and output system than a manifestation ritual.

**Oracle-Selected Intentions**

Instead of allowing users to select their own intention, I redesigned the interaction so that the Oracle randomly assigns an intention. This decision introduced an element of surprise and strengthened the identity of the device as an oracle. Technically, it also allowed me to just used the procimity detection on the color & proximity sensor, since the system only needed to detect whether a token had been inserted.

<img width="2472" height="688" alt="image" src="https://github.com/user-attachments/assets/fe5531c7-47fb-4756-9015-b5d87b6e3a38" />
After changing from user-selected intentions to Oracle-selected intentions, I designed four OLED interfaces corresponding to the four token colors: pink, yellow, blue, and green. Each interaction session randomly presents one of these colors. This design eliminates the need for users to navigate a menu before beginning the ritual.


**Crystal Interaction**

I wanted the crystal to serve as more than a physical enclosure. To make it an active part of the experience, I introduced interactions involving lifting, holding, and returning the crystal. The lift to wake mechanism allows users to activate the system through a natural physical action rather than pressing a button. Picking up and returning the crystal also allows the system to transition between different stages of the ritual.
<img width="1279" height="2275" alt="image" src="https://github.com/user-attachments/assets/0f79f3f8-2e81-49af-b7d3-d3b3967d24bc" />
Here is a close up on how the distance sensor was place

**Multisensory**

The final stage of interaction development focused on creating a more immersive and emotionally engaging experience. 

I incorporated several forms of feedback:
1. OLED instructions and animations to communicate the current interaction stage.
2. Voice guidance to lead users through the ritual.
3. Meditation music to create a calm atmosphere.
4. Sound effects to acknowledge physical actions.
5. AI-generated blessings to conclude the experience.


### 4.2 Physical Design

**Crystal Form and Overall Structure:**

<img width="1420" height="1108" alt="image" src="https://github.com/user-attachments/assets/c04d732b-bf1b-4b14-9d5b-368009c9ae19" />
This diagram illustrates the overall structural design of MANIFEST. The central crystal is removable and contains the OLED display, while the right crystal remains fixed and serves as the token insertion point. The surrounding crystals contribute to the visual composition. The hollow  base provides space for electronic components, sensors, wiring, and token collection. I designed the crystals and base as separate components to make printing, assembly, testing, and modification easier.

**Removable Crystal and Assembly Design:**
<img width="1615" height="969" alt="image" src="https://github.com/user-attachments/assets/6a6b3a2a-6503-47ba-93d6-938fd410caf7" />
This iteration explores how the central crystal can be lifted independently from the rest of the structure. I wanted users to physically hold the crystal during the manifestation ritual rather than interact with a stationary object. The preliminary model used a 220 × 160 × 65 mm base and a 147 mm central crystal to explore the overall proportions, component arrangement, and lifting interaction. 

<img width="1452" height="1083" alt="image" src="https://github.com/user-attachments/assets/96fbba49-307a-421c-91d3-52d76ae1649d" />
To support repeated lifting and returning of the central crystal, I designed docking mechanism with a supporting ledge. The proposed design includes a 6 mm recessed section that helps guide the crystal into a consistent position when returned to the base. This structure is intended to provide stability without permanently attaching the crystal to the enclosure. 


**OLED Mounting Mechanism:**

One of the challenges was integrating the OLED display into the main crystal without disrupting its external appearance.

<img width="960" height="1708" alt="image" src="https://github.com/user-attachments/assets/acdc3dea-8e86-45b5-b951-803010df874f" />
This picture shows the first version of the crystal wasn't large enough for the OLED to be installed
<img width="1279" height="2275" alt="image" src="https://github.com/user-attachments/assets/628641e9-0a8e-4a73-bb55-7ab921c93adb" />
I explored a slide in mounting mechanism consisting of two internal rails. The rails guide the OLED  into positionc and stays there.
This design  allows the OLED to be installed separately from the crystal enclosure.

**Token Insertion Mechanism:**

<img width="1512" height="748" alt="image" src="https://github.com/user-attachments/assets/07c10dce-b0a8-4ae1-b71f-045c0289b0a6" />
The token interaction requires users to physically offer a token and release it into the enclosure. After being released, the token travels downward through the internal detection area.

However, the initial token insertion mechanism relied on gravity to allow tokens to fall past the APDS9960 sensor. During testing, I encountered occasional detection failures because tokens could fall too quickly or pass outside the effective sensing area.
<img width="1616" height="973" alt="image" src="https://github.com/user-attachments/assets/4dd20cae-d3b3-422b-bf0f-cef92634e623" />
<img width="1206" height="1332" alt="image" src="https://github.com/user-attachments/assets/0cadc213-e551-448e-a9c2-454acc462a59" />
To improve detection reliability, I introduced a guide channel that directs the token toward the sensor. The narrowed path reduces variation in the token's falling trajectory and increases the likelihood of successful proximity detection.


**Hardware Placement and Cable Management:**

<img width="1448" height="1086" alt="image" src="https://github.com/user-attachments/assets/dc007f70-fd0e-4893-86b1-a0d54a48fc0d" />
This diagram illustrates an early plan for distributing the electronic components throughout the device. The OLED is located inside the removable central crystal, while the APDS9960 sensor is positioned inside the fixed right crystal to detect token insertion. The VCNL4040 sensor is mounted on the base to detect whether the central crystal is present. Additional cable length is reserved for the OLED so that users can lift and hold the crystal without disconnecting it.


### 4.3 3D Modeling and Fabrication
The physical enclosure was developed through multiple rounds of 3D modeling, printing, fit testing, and assembly.

Rather than printing the entire device as one large structure, I separated the design into individual components. This allowed me to test specific features and modify individual parts without having to reprint the entire enclosure.

**Example bamboo studio 3d print:**
<img width="1216" height="984" alt="image" src="https://github.com/user-attachments/assets/54410506-95bc-4fa3-b3de-7f151cc4ef22" />
base
<img width="1294" height="956" alt="image" src="https://github.com/user-attachments/assets/9857092f-a188-4081-9fc8-f51a324069b1" />
main crystal


**Assemble & Final Product:**
<img width="1080" height="1920" alt="image" src="https://github.com/user-attachments/assets/22e6c0d6-4ac0-4116-b966-168feefadea9" />
<img width="960" height="1708" alt="image" src="https://github.com/user-attachments/assets/97eee8c8-d7da-4466-b62f-9f8ce4a7a23c" />



## 5. Final Interaction

### 5.1 User Interaction Flow
<img width="424" height="1246" alt="image" src="https://github.com/user-attachments/assets/736f4a61-96f4-4934-b2a4-f151933bc286" />
 The interaction begins when the user picks up the central crystal to awaken the oracle. After returning the crystal to its base, the user receives a randomly selected manifestation theme and is guided to find and insert the corresponding colored token. The user then picks up the crystal again and enters the meditation stage, where they can close their eyes, take deep breaths, and focus on their personal intention while listening to background music. There is no fixed time limit, allowing users to complete the ritual at their own pace. When the user returns the crystal to its base, the meditation ends, and the oracle delivers an AI-generated blessing based on the assigned theme. The system then returns to standby, ready for the next user. The entire experience is designed around natural physical actions rather than buttons or menus.
 
### 5.2 Final Demonstration

https://drive.google.com/file/d/1-2nF-2mMD9Pduu3csfisHONQ0oF6YCcV/view?usp=sharing

## 6. Technical Implementation
MANIFEST integrates physical sensors, visual and audio feedback, and locally generated AI content into a single interactive system. A Raspberry Pi serves as the main controller, processing sensor inputs, managing interaction states, and coordinating system responses throughout the manifestation ritual.

### 6.1 Hardware Components
1. Raspberry Pi
2. APDS9960 Color and Proximity Sensor
3. VCNL4040 Proximity Sensor
4. SSD1306 OLED Display
5. USB Speaker
6. Qwiic Cables
7. 3D-Printer
8. Physical Tokens (Laser cut)
<img width="1279" height="2275" alt="image" src="https://github.com/user-attachments/assets/86150e14-2591-4ed3-a822-17d7877019aa" />

### 6.2 System Architecture
<img width="1270" height="1239" alt="image" src="https://github.com/user-attachments/assets/88f688e5-ecee-4ced-a78e-d956ee6b33f4" />
<img width="2275" height="1279" alt="image" src="https://github.com/user-attachments/assets/15d1e498-d2ab-475d-8718-cf7b0913302a" />
<img width="1434" height="1218" alt="image" src="https://github.com/user-attachments/assets/0028b3f3-471e-4044-918e-53bf5ac191d6" />
The APDS9960 sensor detects token insertion, while the VCNL4040 sensor detects whether the central crystal is lifted or returned. Both sensors send data to the Raspberry Pi. Based on the sensor readings and the current interaction state, the Raspberry Pi determines the next system response, including updating the OLED display, playing audio, or generating a personalized blessing. The AI-generated text is converted into speech and played through the speaker.

### 6.3 Sensor Detection
<img width="806" height="1238" alt="image" src="https://github.com/user-attachments/assets/8523d94f-f2af-41b9-9048-811591e06159" />


The interaction is organized into a sequence of states. Each state represents a different stage of the manifestation ritual and determines which physical action the system expects from the user.

The system transitions between states based on sensor readings, allowing users to complete the entire interaction without pressing buttons or navigating menus.

**Token Detection**

The APDS9960 sensor is used to detect token insertion. Although the sensor supports both color and proximity detection, the final implementation disables color recognition and uses only proximity readings.

token_sensor.enable_color = False
token_sensor.enable_proximity = True

TOKEN_DETECT_THRESHOLD = 20
TOKEN_RELEASE_THRESHOLD = 17

The program checks proximity readings every 5 milliseconds while waiting for a token. This short polling interval helps detect tokens as they quickly fall through the guide channel. Using separate detection and release thresholds also helps prevent unintended triggers. Before selecting a new token, the system requires the detection area to remain clear for at least 0.3 seconds.

**Crystal Lift and Return Detection**

The VCNL4040 proximity sensor monitors whether the central crystal is resting on the base or being held by the user.


DOCK_THRESHOLD = 70
LIFT_THRESHOLD = 30
STABLE_TIME = 0.5


A reading of 70 or above indicates that the crystal is docked, while a reading of 30 or below indicates that it has been lifted. A new state must remain stable for at least 0.5 seconds before being accepted. This approach reduces unintended state changes caused by temporary fluctuations in sensor readings or small movements of the crystal.

**Concurrent Processing**

The system uses two separate thread executors to handle voice synthesis and AI generation.


voice_executor = ThreadPoolExecutor(max_workers=1)
ai_executor = ThreadPoolExecutor(max_workers=1)


AI blessing generation begins when the user lifts the crystal for meditation. While the blessing is being generated in the background, the main program continues monitoring the crystal position, updating the OLED animation, and managing audio feedback. This reduces the waiting time at the end of the ritual and allows the interaction to remain responsive.

**Automatic Reset**

After delivering the final blessing, the system displays its idle animation for three seconds and returns to standby mode, ready for the next interaction without requiring a manual restart.


## 7. Testing 

Overall, users responded positively to the manifestation ritual and found the interaction flow logical and easy to follow. Each step made sense and transitioned naturally into the next. However, two usability issues happened during testing. First, users felt that the voice instructions were too slow, making some stages of the interaction feel longer than necessary. Second, users did not immediately realize that they needed to lift the central crystal to activate the system, so I had to provide additional verbal guidance at the beginning. Based on this feedback, future improvements could include increasing the speech rate, shortening some voice instructions, and displaying a clear visual prompt such as "LIFT TO BEGIN" during standby. These changes could make the experience more intuitive and efficient while preserving the calm atmosphere of the ritual.
<img width="960" height="1708" alt="image" src="https://github.com/user-attachments/assets/2c876d08-45e6-4d65-b9f8-f61affd9dc08" />
https://drive.google.com/file/d/1TMw5rGmScoOaCr41_ix6NbzHIyruH1mF/view?usp=sharing

## 8. Reflection

Through this project, I learned that designing an interactive physical device requires much more than developing a functional software system. Physical structure, sensor placement, fabrication tolerances, and user interaction are closely connected. Even a small change in the physical design can significantly affect sensor performance and the overall user experience. I also learned the importance of simplifying a design when certain technical features do not contribute enough to the intended experience. Moving from token color recognition to proximity detection improved the feasibility of the project while introducing a more interesting interaction through the Oracle's random selection. If I were to start this project again, I would begin physical prototyping and user testing earlier. This would allow me to identify structural and usability issues before finalizing the design. Overall, MANIFEST helped me develop a better understanding of how hardware, software, AI, and interaction design can work together to create a meaningful physical experience.


Since this was an individual project, I would allocate the entire $1000 to myself. I was responsible for all aspects of the project.
