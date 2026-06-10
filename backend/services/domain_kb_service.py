"""领域知识库服务：面向具身智能机械臂方向的概念与资料骨架。"""

from __future__ import annotations

import copy
import json
import os
import re
import unicodedata
from typing import Dict, List

from backend import models


DOMAIN_KB = {
    "domain_id": "embodied_robot_arm",
    "title": "具身智能机械臂知识库",
    "subtitle": "面向机械臂方向的概念、方法、平台、数据集与评测知识底座",
    "description": (
        "这个知识库不是围绕单篇论文，而是围绕具身智能机械臂方向的完整概念体系构建："
        "从基础概念、任务类型、学习范式，到平台硬件、数据集、基准与失败模式。"
    ),
    "categories": [
        {
            "id": "foundations",
            "title": "基础概念",
            "description": "机械臂问题的共同底座：感知、控制、坐标系、运动学与动力学。",
            "concept_ids": ["embodied-intelligence", "manipulation", "kinematics", "dynamics", "perception", "control"],
        },
        {
            "id": "tasks",
            "title": "任务与能力",
            "description": "机械臂研究中最常见的任务集合与能力分解。",
            "concept_ids": ["grasping", "pick-and-place", "insertion", "assembly", "tool-use", "bimanual-manipulation", "long-horizon-planning"],
        },
        {
            "id": "methods",
            "title": "方法谱系",
            "description": "从传统规划控制到模仿学习、强化学习和视觉-语言-动作模型。",
            "concept_ids": ["motion-planning", "visual-servoing", "imitation-learning", "reinforcement-learning", "diffusion-policy", "vla-models", "sim-to-real"],
        },
        {
            "id": "platforms",
            "title": "平台与硬件",
            "description": "研究与部署常见的机械臂本体、末端执行器和传感器配置。",
            "concept_ids": ["franka-panda", "ur5", "aloha", "sawyer", "kinova", "end-effector", "tactile-sensing"],
        },
        {
            "id": "data-benchmarks",
            "title": "数据集与基准",
            "description": "驱动比较、复现和泛化研究的核心公开资源。",
            "concept_ids": ["rlbench", "robosuite", "maniskill", "calvin", "robomimic", "open-x-embodiment", "bridgedata-v2"],
        },
        {
            "id": "evaluation",
            "title": "评测与失败模式",
            "description": "成功率、鲁棒性、碰撞与泛化能力是最重要的判断标准。",
            "concept_ids": ["success-rate", "collision-rate", "generalization", "robustness", "safety", "failure-mode"],
        },
        {
            "id": "representative-systems",
            "title": "代表系统",
            "description": "近年机械臂方向最常被引用的系统、模型和开源项目。",
            "concept_ids": ["rt-1", "rt-2", "act", "vima", "bridge-data", "droid", "mobile-aloha"],
        },
    ],
    "concepts": [
        {
            "id": "embodied-intelligence",
            "name": "具身智能",
            "aliases": ["embodied intelligence", "embodied ai"],
            "category": "foundations",
            "summary": "强调智能必须通过身体、感知和动作在真实环境中闭环实现。",
            "prerequisites": ["perception", "control"],
            "related": ["manipulation", "sim-to-real"],
            "source_ids": ["open-x-embodiment", "rt-2"],
            "key_questions": ["具身智能和纯视觉问答有什么区别？", "为什么机械臂离不开闭环控制？"],
        },
        {
            "id": "manipulation",
            "name": "机器人操作",
            "aliases": ["robotic manipulation", "manipulation"],
            "category": "foundations",
            "summary": "机械臂通过抓取、移动、放置、装配等动作对物体施加作用。",
            "prerequisites": ["kinematics", "control"],
            "related": ["grasping", "pick-and-place", "assembly"],
            "source_ids": ["rlbench", "robosuite"],
            "key_questions": ["机械臂任务通常如何分解？", "操作和抓取是什么关系？"],
        },
        {
            "id": "kinematics",
            "name": "运动学",
            "aliases": ["forward kinematics", "inverse kinematics"],
            "category": "foundations",
            "summary": "描述机械臂关节角、末端位姿和坐标系之间的几何关系。",
            "prerequisites": ["embodied-intelligence"],
            "related": ["dynamics", "motion-planning"],
            "source_ids": ["franka-panda", "ur5"],
            "key_questions": ["逆运动学为什么重要？", "坐标系标定如何影响抓取？"],
        },
        {
            "id": "dynamics",
            "name": "动力学",
            "aliases": ["robot dynamics", "torque control"],
            "category": "foundations",
            "summary": "建模力、力矩、惯性和摩擦对机械臂运动的影响。",
            "prerequisites": ["kinematics"],
            "related": ["control", "tactile-sensing"],
            "source_ids": ["franka-panda"],
            "key_questions": ["为什么精细操作需要力控？", "动力学建模如何帮助插拔任务？"],
        },
        {
            "id": "perception",
            "name": "感知",
            "aliases": ["vision", "state estimation"],
            "category": "foundations",
            "summary": "通过相机、深度、力觉和本体感知获取环境与自身状态。",
            "prerequisites": ["embodied-intelligence"],
            "related": ["visual-servoing", "tactile-sensing"],
            "source_ids": ["calvin", "maniskill"],
            "key_questions": ["视觉和力觉如何互补？", "遮挡场景如何稳定定位？"],
        },
        {
            "id": "control",
            "name": "控制",
            "aliases": ["feedback control", "closed-loop control"],
            "category": "foundations",
            "summary": "将目标轨迹或动作指令转成关节、速度或力矩命令。",
            "prerequisites": ["kinematics", "dynamics"],
            "related": ["motion-planning", "visual-servoing", "safety"],
            "source_ids": ["franka-panda"],
            "key_questions": ["位置控制和力矩控制有什么差别？", "为什么闭环比开环稳健？"],
        },
        {
            "id": "grasping",
            "name": "抓取",
            "aliases": ["grasp", "gripping"],
            "category": "tasks",
            "summary": "机械臂最基础的操作任务，通常是后续放置和装配的前置步骤。",
            "prerequisites": ["perception", "control"],
            "related": ["pick-and-place", "tactile-sensing"],
            "source_ids": ["robosuite", "robomimic"],
            "key_questions": ["抓取成功率怎么定义？", "为什么抓取在真实世界更难？"],
        },
        {
            "id": "pick-and-place",
            "name": "抓放",
            "aliases": ["pick and place"],
            "category": "tasks",
            "summary": "先抓起目标，再放到指定位置，是机械臂基准任务中最常见的组合任务。",
            "prerequisites": ["grasping", "motion-planning"],
            "related": ["grasping", "assembly"],
            "source_ids": ["rlbench", "maniskill"],
            "key_questions": ["抓放任务的评测指标是什么？", "怎样让抓放跨物体泛化？"],
        },
        {
            "id": "insertion",
            "name": "插入/插拔",
            "aliases": ["peg insertion", "plug insertion"],
            "category": "tasks",
            "summary": "要求机械臂在强接触约束下完成高精度装配或插接。",
            "prerequisites": ["control", "dynamics"],
            "related": ["assembly", "tactile-sensing"],
            "source_ids": ["maniskill", "robosuite"],
            "key_questions": ["为什么插入任务需要力觉？", "高精度任务为什么容易失败？"],
        },
        {
            "id": "assembly",
            "name": "装配",
            "aliases": ["assembly"],
            "category": "tasks",
            "summary": "把多个零件组合成目标结构，通常涉及长时序、接触丰富和容错要求。",
            "prerequisites": ["planning", "control"],
            "related": ["long-horizon-planning", "insertion"],
            "source_ids": ["calvin", "maniskill"],
            "key_questions": ["装配和抓放相比难在哪里？", "长时序任务怎样评测？"],
        },
        {
            "id": "tool-use",
            "name": "工具使用",
            "aliases": ["tool use"],
            "category": "tasks",
            "summary": "借助工具完成更复杂的操作，例如拨杆、推拉和辅助装配。",
            "prerequisites": ["perception", "planning"],
            "related": ["manipulation", "long-horizon-planning"],
            "source_ids": ["rt-1", "rt-2"],
            "key_questions": ["工具使用为什么容易泛化失败？", "具身智能里的工具使用算什么能力？"],
        },
        {
            "id": "bimanual-manipulation",
            "name": "双臂操作",
            "aliases": ["bimanual", "two-arm manipulation"],
            "category": "tasks",
            "summary": "利用两只机械臂协作完成搬运、装配或协同控制任务。",
            "prerequisites": ["planning", "control"],
            "related": ["assembly", "long-horizon-planning"],
            "source_ids": ["aloha", "mobile-aloha"],
            "key_questions": ["双臂协同的难点是什么？", "多臂任务如何分配动作？"],
        },
        {
            "id": "long-horizon-planning",
            "name": "长时序规划",
            "aliases": ["long horizon planning"],
            "category": "tasks",
            "summary": "把多步子任务串成连续策略，是复杂机器人操作的核心挑战。",
            "prerequisites": ["planning", "control"],
            "related": ["assembly", "tool-use"],
            "source_ids": ["calvin", "rt-1"],
            "key_questions": ["长时序任务为什么会累积误差？", "如何缓解策略漂移？"],
        },
        {
            "id": "motion-planning",
            "name": "运动规划",
            "aliases": ["path planning"],
            "category": "methods",
            "summary": "在几何和动力学约束下生成无碰轨迹，常与控制器协同使用。",
            "prerequisites": ["kinematics"],
            "related": ["control", "safety"],
            "source_ids": ["franka-panda"],
            "key_questions": ["规划和学习策略如何结合？", "为什么很多系统仍需要传统规划器？"],
        },
        {
            "id": "visual-servoing",
            "name": "视觉伺服",
            "aliases": ["visual servoing"],
            "category": "methods",
            "summary": "基于视觉反馈实时修正机械臂动作，强调闭环控制与在线修正。",
            "prerequisites": ["perception", "control"],
            "related": ["motion-planning", "safety"],
            "source_ids": ["robosuite"],
            "key_questions": ["视觉伺服为什么适合动态场景？", "它和端到端策略有什么区别？"],
        },
        {
            "id": "imitation-learning",
            "name": "模仿学习",
            "aliases": ["behavior cloning", "bc", "模仿学习"],
            "category": "methods",
            "summary": "直接从专家演示学习策略，是机械臂学习中最常见的起点。",
            "prerequisites": ["perception", "control"],
            "related": ["robomimic", "act"],
            "source_ids": ["robomimic", "act"],
            "key_questions": ["模仿学习为什么容易分布漂移？", "演示数据如何质量控制？"],
        },
        {
            "id": "reinforcement-learning",
            "name": "强化学习",
            "aliases": ["rl"],
            "category": "methods",
            "summary": "通过奖励信号优化策略，在仿真中常见，真实世界通常需要样本效率和安全约束。",
            "prerequisites": ["control"],
            "related": ["sim-to-real", "maniskill"],
            "source_ids": ["maniskill", "metaworld"],
            "key_questions": ["为什么真实机械臂里 RL 更难？", "奖励设计如何影响收敛？"],
        },
        {
            "id": "diffusion-policy",
            "name": "Diffusion Policy",
            "aliases": ["diffusion policy", "扩散策略"],
            "category": "methods",
            "summary": "用扩散模型生成动作序列，常用于连续控制和复杂操作轨迹生成。",
            "prerequisites": ["imitation-learning"],
            "related": ["vla-models", "sim-to-real"],
            "source_ids": ["robomimic", "bridge-data-v2"],
            "key_questions": ["为什么扩散策略适合机器人控制？", "它和普通行为克隆有什么不同？"],
        },
        {
            "id": "vla-models",
            "name": "视觉-语言-动作模型",
            "aliases": ["vla", "vision-language-action", "视觉语言动作模型", "视觉-语言-动作模型", "视觉语言动作"],
            "category": "methods",
            "summary": "把视觉、语言指令和动作统一到一个策略接口中，强调通用操作能力。",
            "prerequisites": ["perception", "imitation-learning"],
            "related": ["rt-1", "rt-2"],
            "source_ids": ["rt-1", "rt-2"],
            "key_questions": ["VLA 为什么是机械臂研究热点？", "语言如何帮助策略泛化？"],
        },
        {
            "id": "sim-to-real",
            "name": "仿真到现实迁移",
            "aliases": ["sim2real", "sim to real"],
            "category": "methods",
            "summary": "把仿真学到的策略迁移到真实机器人，核心在于缩小域差距。",
            "prerequisites": ["perception", "control"],
            "related": ["robustness", "generalization"],
            "source_ids": ["rlbench", "robosuite", "maniskill"],
            "key_questions": ["为什么 sim-to-real 总有落差？", "如何做域随机化？"],
        },
        {
            "id": "tactile-sensing",
            "name": "触觉感知",
            "aliases": ["tactile", "force sensing"],
            "category": "platforms",
            "summary": "通过触觉或力觉补足视觉信息，特别适合接触丰富操作。",
            "prerequisites": ["perception"],
            "related": ["dynamics", "insertion"],
            "source_ids": ["aloha"],
            "key_questions": ["触觉什么时候比视觉更重要？", "为什么装配任务需要力觉？"],
        },
        {
            "id": "end-effector",
            "name": "末端执行器",
            "aliases": ["gripper", "tool head"],
            "category": "platforms",
            "summary": "机械臂最末端的执行部件，决定抓取、夹持和接触方式。",
            "prerequisites": ["control"],
            "related": ["grasping", "tool-use"],
            "source_ids": ["franka-panda", "ur5"],
            "key_questions": ["夹爪和吸盘有什么差别？", "末端执行器怎么影响任务设计？"],
        },
        {
            "id": "franka-panda",
            "name": "Franka Panda",
            "aliases": ["franka"],
            "category": "platforms",
            "summary": "机械臂研究中高频出现的通用研究平台之一。",
            "prerequisites": ["kinematics"],
            "related": ["control", "grasping"],
            "source_ids": ["robosuite", "robomimic"],
            "key_questions": ["为什么 Franka 常用作研究平台？", "它适合哪些任务？"],
        },
        {
            "id": "ur5",
            "name": "UR5",
            "aliases": ["universal robots ur5"],
            "category": "platforms",
            "summary": "工业机械臂平台，常用于部署和抓取相关研究。",
            "prerequisites": ["control"],
            "related": ["motion-planning", "safety"],
            "source_ids": ["bridge-data-v2"],
            "key_questions": ["工业臂和研究臂有什么差别？", "为什么工业场景更看重安全？"],
        },
        {
            "id": "aloha",
            "name": "ALOHA",
            "aliases": ["aloha robot"],
            "category": "platforms",
            "summary": "用于双臂与遥操作示教的低成本平台，适合收集操作演示。",
            "prerequisites": ["control", "bimanual-manipulation"],
            "related": ["mobile-aloha", "imitation-learning"],
            "source_ids": ["aloha", "mobile-aloha"],
            "key_questions": ["为什么 ALOHA 在示教采集里受欢迎？", "双臂数据怎么组织？"],
        },
        {
            "id": "sawyer",
            "name": "Sawyer",
            "aliases": ["rethink sawyer"],
            "category": "platforms",
            "summary": "经典研究平台，常出现在早期机器人学习与控制实验中。",
            "prerequisites": ["control"],
            "related": ["imitation-learning", "grasping"],
            "source_ids": ["robosuite"],
            "key_questions": ["研究平台选择会影响什么？", "为什么不同本体难以直接迁移？"],
        },
        {
            "id": "kinova",
            "name": "Kinova",
            "aliases": ["kinova arm"],
            "category": "platforms",
            "summary": "适合研究与服务场景的机械臂系列。",
            "prerequisites": ["control"],
            "related": ["safety", "grasping"],
            "source_ids": ["bridge-data-v2"],
            "key_questions": ["服务机器人里机械臂要考虑什么？", "本体差异如何影响策略？"],
        },
        {
            "id": "rlbench",
            "name": "RLBench",
            "aliases": ["rlbench"],
            "category": "data-benchmarks",
            "summary": "面向机器人操作的多任务仿真基准，常用于模仿学习与泛化研究。",
            "prerequisites": ["manipulation"],
            "related": ["imitation-learning", "generalization"],
            "source_ids": ["rlbench"],
            "key_questions": ["RLBench 为什么常被引用？", "它适合评测什么能力？"],
        },
        {
            "id": "robosuite",
            "name": "RoboSuite",
            "aliases": ["robosuite"],
            "category": "data-benchmarks",
            "summary": "提供标准化机械臂仿真任务和控制接口的工具箱。",
            "prerequisites": ["control"],
            "related": ["motion-planning", "sim-to-real"],
            "source_ids": ["robosuite"],
            "key_questions": ["RoboSuite 的价值是什么？", "为什么很多论文拿它做控制实验？"],
        },
        {
            "id": "maniskill",
            "name": "ManiSkill",
            "aliases": ["maniskill"],
            "category": "data-benchmarks",
            "summary": "面向灵巧操作和强化学习的仿真平台与基准。",
            "prerequisites": ["reinforcement-learning"],
            "related": ["insertion", "assembly"],
            "source_ids": ["maniskill"],
            "key_questions": ["ManiSkill 和 RL 研究怎么结合？", "它适合哪些操作任务？"],
        },
        {
            "id": "calvin",
            "name": "CALVIN",
            "aliases": ["calvin"],
            "category": "data-benchmarks",
            "summary": "强调长时序任务与跨场景泛化的机器人操作基准。",
            "prerequisites": ["long-horizon-planning"],
            "related": ["generalization", "assembly"],
            "source_ids": ["calvin"],
            "key_questions": ["为什么 CALVIN 适合长时序？", "它考察的是哪类泛化？"],
        },
        {
            "id": "robomimic",
            "name": "RoboMimic",
            "aliases": ["robomimic"],
            "category": "data-benchmarks",
            "summary": "围绕模仿学习与操作任务的数据和训练基准。",
            "prerequisites": ["imitation-learning"],
            "related": ["diffusion-policy", "grasping"],
            "source_ids": ["robomimic", "diffusion-policy"],
            "key_questions": ["RoboMimic 为什么适合做 imitation baseline？", "它支持哪些数据形态？"],
        },
        {
            "id": "open-x-embodiment",
            "name": "Open X-Embodiment",
            "aliases": ["open x embodiment", "oxe"],
            "category": "data-benchmarks",
            "summary": "跨机器人、跨任务的大规模开放机器人数据与学习计划。",
            "prerequisites": ["embodied-intelligence"],
            "related": ["vla-models", "generalization"],
            "source_ids": ["open-x-embodiment", "rt-2"],
            "key_questions": ["为什么开放数据集对机械臂很重要？", "跨机器人学习难在哪里？"],
        },
        {
            "id": "bridgedata-v2",
            "name": "BridgeData V2",
            "aliases": ["bridge data v2"],
            "category": "data-benchmarks",
            "summary": "来自真实操作场景的机器人演示数据，常用于跨场景策略学习。",
            "prerequisites": ["imitation-learning"],
            "related": ["diffusion-policy", "generalization"],
            "source_ids": ["bridge-data-v2"],
            "key_questions": ["真实演示数据为何宝贵？", "它如何帮助 sim-to-real？"],
        },
        {
            "id": "success-rate",
            "name": "成功率",
            "aliases": ["sr", "success rate"],
            "category": "evaluation",
            "summary": "最常见的机械臂任务评估指标，衡量任务是否完成。",
            "prerequisites": ["task-definition"],
            "related": ["robustness", "generalization"],
            "source_ids": ["rlbench", "maniskill"],
            "key_questions": ["成功率能反映什么？", "为何还需要看成功率之外的指标？"],
        },
        {
            "id": "collision-rate",
            "name": "碰撞率",
            "aliases": ["collision rate"],
            "category": "evaluation",
            "summary": "衡量控制策略是否会造成不安全接触或碰撞。",
            "prerequisites": ["safety"],
            "related": ["control", "safety"],
            "source_ids": ["maniskill"],
            "key_questions": ["为什么碰撞率在真实系统里很关键？", "它如何影响可部署性？"],
        },
        {
            "id": "generalization",
            "name": "泛化能力",
            "aliases": ["generalization"],
            "category": "evaluation",
            "summary": "模型在新物体、新场景或新机器人上的表现能力。",
            "prerequisites": ["sim-to-real"],
            "related": ["open-x-embodiment", "calvin"],
            "source_ids": ["open-x-embodiment", "calvin"],
            "key_questions": ["泛化能力如何验证？", "为什么机械臂研究离不开跨场景评测？"],
        },
        {
            "id": "robustness",
            "name": "鲁棒性",
            "aliases": ["robustness"],
            "category": "evaluation",
            "summary": "策略面对噪声、遮挡、偏差和接触不确定性时的稳定程度。",
            "prerequisites": ["perception", "control"],
            "related": ["safety", "failure-mode"],
            "source_ids": ["calvin", "maniskill"],
            "key_questions": ["鲁棒性和泛化有什么差别？", "怎样让策略不怕噪声？"],
        },
        {
            "id": "safety",
            "name": "安全性",
            "aliases": ["robot safety"],
            "category": "evaluation",
            "summary": "确保机械臂不会对人、物体和环境造成危险。",
            "prerequisites": ["control"],
            "related": ["collision-rate", "failure-mode"],
            "source_ids": ["ur5", "maniskill"],
            "key_questions": ["真实部署里为什么安全优先？", "怎么给机械臂做约束？"],
        },
        {
            "id": "failure-mode",
            "name": "失败模式",
            "aliases": ["failure mode"],
            "category": "evaluation",
            "summary": "描述策略在哪些条件下会失败，以及失败如何传播。",
            "prerequisites": ["robustness"],
            "related": ["generalization", "safety"],
            "source_ids": ["calvin", "open-x-embodiment"],
            "key_questions": ["为什么分析失败模式很重要？", "如何定位抓取失败的根因？"],
        },
        {
            "id": "rt-1",
            "name": "RT-1",
            "aliases": ["robot transformer 1"],
            "category": "representative-systems",
            "summary": "将语言条件输入到机器人策略中，推动了通用操作模型的发展。",
            "prerequisites": ["vla-models"],
            "related": ["tool-use", "generalization"],
            "source_ids": ["rt-1"],
            "key_questions": ["RT-1 为什么重要？", "它改变了什么研究方向？"],
        },
        {
            "id": "rt-2",
            "name": "RT-2",
            "aliases": ["robot transformer 2"],
            "category": "representative-systems",
            "summary": "把更大规模的视觉-语言知识引入机器人控制，强化了通用迁移能力讨论。",
            "prerequisites": ["vla-models"],
            "related": ["open-x-embodiment", "generalization"],
            "source_ids": ["rt-2"],
            "key_questions": ["RT-2 和 RT-1 的关系是什么？", "为什么它被视为具身智能里程碑？"],
        },
        {
            "id": "act",
            "name": "ACT",
            "aliases": ["action chunking transformer"],
            "category": "representative-systems",
            "summary": "通过动作分块建模长时序控制，是演示学习与操作策略的重要基线。",
            "prerequisites": ["imitation-learning"],
            "related": ["long-horizon-planning", "robomimic"],
            "source_ids": ["act"],
            "key_questions": ["ACT 为什么适合长任务？", "动作分块解决了什么问题？"],
        },
        {
            "id": "vima",
            "name": "VIMA",
            "aliases": ["vima"],
            "category": "representative-systems",
            "summary": "把多模态输入和可组合任务统一到一个策略框架中。",
            "prerequisites": ["vla-models"],
            "related": ["manipulation", "generalization"],
            "source_ids": ["vima"],
            "key_questions": ["VIMA 体现了什么研究趋势？", "为什么多模态对机械臂有帮助？"],
        },
        {
            "id": "bridge-data",
            "name": "BridgeData",
            "aliases": ["bridge data"],
            "category": "representative-systems",
            "summary": "真实演示数据集家族，推动了大规模机器人模仿学习。",
            "prerequisites": ["imitation-learning"],
            "related": ["bridgedata-v2", "diffusion-policy"],
            "source_ids": ["bridge-data-v2"],
            "key_questions": ["为什么真实演示数据比仿真更难得？", "BridgeData 对策略训练有什么作用？"],
        },
        {
            "id": "droid",
            "name": "DROID",
            "aliases": ["droid dataset"],
            "category": "representative-systems",
            "summary": "大规模真实机器人操作数据资源，强调多场景、多任务与开放训练。",
            "prerequisites": ["imitation-learning"],
            "related": ["open-x-embodiment", "generalization"],
            "source_ids": ["droid"],
            "key_questions": ["为什么大规模真实数据这么关键？", "它和开源策略训练有什么关系？"],
        },
        {
            "id": "mobile-aloha",
            "name": "Mobile ALOHA",
            "aliases": ["mobile aloha"],
            "category": "representative-systems",
            "summary": "把移动底盘和双臂操作结合起来，扩展了机械臂研究的空间。",
            "prerequisites": ["bimanual-manipulation"],
            "related": ["tool-use", "long-horizon-planning"],
            "source_ids": ["mobile-aloha"],
            "key_questions": ["移动+双臂为什么更难？", "它代表了什么系统方向？"],
        },
    ],
    "relations": [
        {"source_id": "embodied-intelligence", "predicate": "includes", "target_id": "manipulation", "note": "具身智能的重要落点之一"},
        {"source_id": "manipulation", "predicate": "requires", "target_id": "kinematics", "note": "空间运动与位姿关系"},
        {"source_id": "manipulation", "predicate": "requires", "target_id": "control", "note": "动作执行必须闭环"},
        {"source_id": "grasping", "predicate": "is_subtask_of", "target_id": "pick-and-place", "note": "抓取通常是抓放前半段"},
        {"source_id": "pick-and-place", "predicate": "leads_to", "target_id": "assembly", "note": "抓放是装配的基础能力"},
        {"source_id": "imitation-learning", "predicate": "supports", "target_id": "diffusion-policy", "note": "扩散策略常建立在演示学习上"},
        {"source_id": "vla-models", "predicate": "represented_by", "target_id": "rt-1", "note": "语言条件机器人模型的代表"},
        {"source_id": "vla-models", "predicate": "represented_by", "target_id": "rt-2", "note": "更大规模的通用机器人模型"},
        {"source_id": "sim-to-real", "predicate": "checked_by", "target_id": "generalization", "note": "迁移效果体现在泛化上"},
        {"source_id": "success-rate", "predicate": "is_measured_in", "target_id": "rlbench", "note": "基准常以成功率作为主指标"},
        {"source_id": "robustness", "predicate": "is_related_to", "target_id": "failure-mode", "note": "失败分析是鲁棒性的镜像"},
        {"source_id": "safety", "predicate": "constrains", "target_id": "collision-rate", "note": "安全约束会压低碰撞率"},
        {"source_id": "open-x-embodiment", "predicate": "enables", "target_id": "generalization", "note": "跨机器人数据支持迁移学习"},
        {"source_id": "aloha", "predicate": "enables", "target_id": "bimanual-manipulation", "note": "适合双臂示教与协作"},
    ],
    "sources": [
        {"id": "rlbench", "title": "RLBench", "source_type": "benchmark", "year": 2019, "summary": "多任务机器人操作基准。", "why_it_matters": "适合评测泛化和模仿学习。", "tags": ["benchmark", "manipulation", "imitation-learning"]},
        {"id": "robosuite", "title": "RoboSuite", "source_type": "benchmark", "year": 2020, "summary": "标准化机械臂仿真工具箱。", "why_it_matters": "适合控制、规划与 sim-to-real 的基线比较。", "tags": ["benchmark", "control", "simulation"]},
        {"id": "maniskill", "title": "ManiSkill", "source_type": "benchmark", "year": 2022, "summary": "灵巧操作与强化学习平台。", "why_it_matters": "适合接触丰富任务和强化学习实验。", "tags": ["benchmark", "reinforcement-learning", "manipulation"]},
        {"id": "calvin", "title": "CALVIN", "source_type": "benchmark", "year": 2022, "summary": "长时序操作基准。", "why_it_matters": "强调任务链、记忆和跨场景泛化。", "tags": ["benchmark", "long-horizon", "generalization"]},
        {"id": "robomimic", "title": "RoboMimic", "source_type": "framework", "year": 2021, "summary": "模仿学习与操作数据训练框架。", "why_it_matters": "是大量抓取和操作策略的常用训练基线。", "tags": ["framework", "imitation-learning"]},
        {"id": "open-x-embodiment", "title": "Open X-Embodiment", "source_type": "dataset", "year": 2023, "summary": "跨机器人开放数据计划。", "why_it_matters": "推动通用机器人策略与跨平台迁移。", "tags": ["dataset", "multi-robot", "foundation-model"]},
        {"id": "rt-1", "title": "RT-1", "source_type": "system", "year": 2022, "summary": "语言条件机器人策略。", "why_it_matters": "代表视觉-语言-动作路线。", "tags": ["system", "vla", "robot-policy"]},
        {"id": "rt-2", "title": "RT-2", "source_type": "system", "year": 2023, "summary": "更大规模的通用机器人模型。", "why_it_matters": "强化了具身基础模型的方向讨论。", "tags": ["system", "vla", "foundation-model"]},
        {"id": "diffusion-policy", "title": "Diffusion Policy", "source_type": "method", "year": 2023, "summary": "扩散式动作生成策略。", "why_it_matters": "把生成模型引入连续控制。", "tags": ["method", "imitation-learning", "control"]},
        {"id": "act", "title": "ACT", "source_type": "method", "year": 2023, "summary": "动作分块 Transformer。", "why_it_matters": "适合长时序演示学习和复杂操作。", "tags": ["method", "long-horizon", "imitation-learning"]},
        {"id": "vima", "title": "VIMA", "source_type": "system", "year": 2023, "summary": "多模态可组合机器人策略。", "why_it_matters": "说明语言和视觉可协同提升泛化。", "tags": ["system", "multimodal", "manipulation"]},
        {"id": "bridge-data-v2", "title": "BridgeData V2", "source_type": "dataset", "year": 2023, "summary": "真实机器人演示数据。", "why_it_matters": "对真实世界策略训练和迁移很关键。", "tags": ["dataset", "real-world", "imitation-learning"]},
        {"id": "aloha", "title": "ALOHA", "source_type": "platform", "year": 2023, "summary": "低成本双臂遥操作平台。", "why_it_matters": "便于采集双臂协作演示。", "tags": ["platform", "bimanual", "teleoperation"]},
        {"id": "mobile-aloha", "title": "Mobile ALOHA", "source_type": "platform", "year": 2024, "summary": "移动底盘 + 双臂操作平台。", "why_it_matters": "把移动与操作结合起来。", "tags": ["platform", "mobile-manipulation", "bimanual"]},
        {"id": "droid", "title": "DROID", "source_type": "dataset", "year": 2024, "summary": "大规模真实机器人操作数据。", "why_it_matters": "支持更大规模和更多样的具身训练。", "tags": ["dataset", "real-world", "foundation-model"]},
    ],
    "highlight_questions": [
        "机械臂方向的核心概念有哪些？",
        "模仿学习、强化学习和 VLA 的区别是什么？",
        "为什么 sim-to-real 在机械臂里这么难？",
        "哪些数据集和基准最适合做抓取/装配？",
    ],
}


GENERIC_DOMAIN_KB_TEMPLATE = {
    "domain_id": "project_research_domain",
    "title": "项目领域知识库",
    "subtitle": "围绕项目目标组织概念、方法、数据、评测与证据",
    "description": "该知识库用于承接任意研究方向，强调问题定义、方法路线、实验设计和证据追溯。",
    "categories": [
        {
            "id": "problem-space",
            "title": "问题空间",
            "description": "研究对象、任务定义、约束条件与应用场景。",
            "concept_ids": ["research-problem", "task-definition", "assumptions", "application-scope"],
        },
        {
            "id": "methods",
            "title": "方法与基线",
            "description": "核心方法、基线系统、训练/推理流程和关键模块。",
            "concept_ids": ["method-family", "baseline", "modeling-choice", "training-strategy"],
        },
        {
            "id": "data-evaluation",
            "title": "数据与评测",
            "description": "数据来源、指标、对比协议和误差分析。",
            "concept_ids": ["dataset", "metric", "ablation", "error-analysis"],
        },
        {
            "id": "evidence-quality",
            "title": "证据与可信度",
            "description": "可复现性、外部验证、失败案例与潜在偏差。",
            "concept_ids": ["reproducibility", "external-validity", "failure-mode", "threats-to-validity"],
        },
    ],
    "concepts": [
        {
            "id": "research-problem",
            "name": "研究问题",
            "aliases": ["problem statement", "research question"],
            "category": "problem-space",
            "summary": "明确系统要解决的核心问题与边界条件。",
            "prerequisites": [],
            "related": ["task-definition", "assumptions"],
            "source_ids": ["project-papers"],
            "key_questions": ["我们到底在解决什么问题？", "问题边界是否清晰？"],
        },
        {
            "id": "task-definition",
            "name": "任务定义",
            "aliases": ["task setup"],
            "category": "problem-space",
            "summary": "定义输入、输出、约束、目标函数与成功标准。",
            "prerequisites": ["research-problem"],
            "related": ["metric", "application-scope"],
            "source_ids": ["project-papers"],
            "key_questions": ["任务输入输出是什么？", "成功如何判定？"],
        },
        {
            "id": "baseline",
            "name": "基线方法",
            "aliases": ["baseline model", "baseline system"],
            "category": "methods",
            "summary": "用于比较新方法是否有效的参考系统。",
            "prerequisites": ["task-definition"],
            "related": ["ablation", "metric"],
            "source_ids": ["project-papers", "leaderboard"],
            "key_questions": ["和哪些基线比较才公平？", "提升是否显著？"],
        },
        {
            "id": "modeling-choice",
            "name": "建模选择",
            "aliases": ["model design", "architecture choice"],
            "category": "methods",
            "summary": "关键模块与表示学习方案如何影响性能与泛化。",
            "prerequisites": ["research-problem"],
            "related": ["training-strategy", "error-analysis"],
            "source_ids": ["project-papers", "open-source"],
            "key_questions": ["为什么采用这种建模方式？", "结构改动带来什么收益？"],
        },
        {
            "id": "dataset",
            "name": "数据集",
            "aliases": ["data source", "benchmark dataset"],
            "category": "data-evaluation",
            "summary": "训练与评测所依赖的数据来源及其覆盖范围。",
            "prerequisites": ["task-definition"],
            "related": ["metric", "external-validity"],
            "source_ids": ["project-papers", "leaderboard"],
            "key_questions": ["数据是否覆盖真实分布？", "是否存在偏差？"],
        },
        {
            "id": "metric",
            "name": "评测指标",
            "aliases": ["evaluation metric"],
            "category": "data-evaluation",
            "summary": "衡量模型有效性、效率与稳健性的核心指标。",
            "prerequisites": ["task-definition"],
            "related": ["baseline", "ablation"],
            "source_ids": ["project-papers", "leaderboard"],
            "key_questions": ["指标是否反映真实目标？", "是否存在单一指标误导？"],
        },
        {
            "id": "ablation",
            "name": "消融实验",
            "aliases": ["ablation study"],
            "category": "data-evaluation",
            "summary": "拆分组件贡献，验证关键模块是否必要。",
            "prerequisites": ["modeling-choice", "metric"],
            "related": ["baseline", "error-analysis"],
            "source_ids": ["project-papers"],
            "key_questions": ["性能提升来自哪里？", "是否只是训练技巧导致？"],
        },
        {
            "id": "error-analysis",
            "name": "误差分析",
            "aliases": ["error analysis"],
            "category": "data-evaluation",
            "summary": "从错误样本中定位系统瓶颈与失效触发条件。",
            "prerequisites": ["metric"],
            "related": ["failure-mode", "ablation"],
            "source_ids": ["project-papers"],
            "key_questions": ["错误主要集中在哪些场景？", "是数据问题还是方法问题？"],
        },
        {
            "id": "external-validity",
            "name": "外部有效性",
            "aliases": ["external validity"],
            "category": "evidence-quality",
            "summary": "结论能否推广到不同数据、场景或任务设置。",
            "prerequisites": ["dataset", "metric"],
            "related": ["threats-to-validity", "reproducibility"],
            "source_ids": ["project-papers", "leaderboard"],
            "key_questions": ["结论是否可跨数据集成立？", "换场景后性能如何变化？"],
        },
        {
            "id": "reproducibility",
            "name": "可复现性",
            "aliases": ["reproducibility"],
            "category": "evidence-quality",
            "summary": "结果能否在公开代码、配置和数据条件下被独立复现。",
            "prerequisites": ["dataset", "metric"],
            "related": ["external-validity", "threats-to-validity"],
            "source_ids": ["open-source", "project-papers"],
            "key_questions": ["复现门槛高不高？", "关键超参是否透明？"],
        },
        {
            "id": "failure-mode",
            "name": "失败模式",
            "aliases": ["failure case"],
            "category": "evidence-quality",
            "summary": "系统在何种输入或场景下会失效，以及原因是什么。",
            "prerequisites": ["error-analysis"],
            "related": ["threats-to-validity", "external-validity"],
            "source_ids": ["project-papers"],
            "key_questions": ["系统最常见失败点是什么？", "失败可否缓解？"],
        },
        {
            "id": "threats-to-validity",
            "name": "有效性威胁",
            "aliases": ["validity threats", "bias"],
            "category": "evidence-quality",
            "summary": "识别实验设计中的偏差来源与外推风险。",
            "prerequisites": ["dataset", "metric"],
            "related": ["external-validity", "failure-mode"],
            "source_ids": ["project-papers"],
            "key_questions": ["结论是否可外推？", "有哪些隐藏偏差？"],
        },
    ],
    "relations": [
        {"source_id": "research-problem", "predicate": "defines", "target_id": "task-definition", "note": "问题定义决定任务形式"},
        {"source_id": "task-definition", "predicate": "selects", "target_id": "metric", "note": "任务目标决定评测指标"},
        {"source_id": "baseline", "predicate": "is_compared_by", "target_id": "metric", "note": "基线比较依赖统一指标"},
        {"source_id": "modeling-choice", "predicate": "validated_by", "target_id": "ablation", "note": "建模收益应由消融支撑"},
        {"source_id": "dataset", "predicate": "affects", "target_id": "external-validity", "note": "数据覆盖影响外部有效性"},
        {"source_id": "error-analysis", "predicate": "reveals", "target_id": "failure-mode", "note": "误差分析揭示失败原因"},
        {"source_id": "reproducibility", "predicate": "supports", "target_id": "external-validity", "note": "可复现性提升证据可信度"},
        {"source_id": "threats-to-validity", "predicate": "constrains", "target_id": "external-validity", "note": "有效性威胁限制结论外推"},
    ],
    "sources": [
        {
            "id": "project-papers",
            "title": "项目内论文集",
            "source_type": "project",
            "year": None,
            "summary": "当前项目导入并解析的论文集合。",
            "why_it_matters": "这是与你研究目标最直接相关的一手证据来源。",
            "tags": ["project", "evidence", "primary-source"],
        },
        {
            "id": "leaderboard",
            "title": "公开基准与排行榜",
            "source_type": "benchmark",
            "year": None,
            "summary": "用于横向比较方法效果的公开评测资源。",
            "why_it_matters": "帮助判断当前结果在社区中的相对位置。",
            "tags": ["benchmark", "comparison", "metric"],
        },
        {
            "id": "open-source",
            "title": "开源实现与复现实验",
            "source_type": "code",
            "year": None,
            "summary": "与项目主题相关的代码仓库和复现报告。",
            "why_it_matters": "支撑可复现性评估和工程落地。",
            "tags": ["code", "reproducibility", "engineering"],
        },
    ],
    "highlight_questions": [
        "这个项目的核心研究问题是什么？",
        "应该优先比较哪些基线和指标？",
        "哪些证据最能支撑我们的结论？",
        "当前结论有哪些有效性威胁？",
    ],
}


class DomainKnowledgeBaseService:
    """面向机械臂方向的轻量领域知识库。"""

    storage_dir = "workspace/domain_kb"

    def _project_path(self, project_id: int) -> str:
        os.makedirs(self.storage_dir, exist_ok=True)
        return os.path.join(self.storage_dir, f"project_{project_id}.json")

    def _load_project_overlay(self, project_id: int) -> Dict:
        path = self._project_path(project_id)
        if not os.path.exists(path):
            return {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_project_overlay(self, project_id: int, overlay: Dict) -> None:
        path = self._project_path(project_id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(overlay, f, ensure_ascii=False, indent=2)

    @staticmethod
    def _slug(value: str) -> str:
        text = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
        text = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
        return text or "custom-concept"

    def _base_for_project(self, project: models.Project) -> Dict:
        if self._is_robotics_project(project):
            data = copy.deepcopy(DOMAIN_KB)
        else:
            data = copy.deepcopy(GENERIC_DOMAIN_KB_TEMPLATE)

        data["title"] = f"{project.name} · 领域知识库"
        data["subtitle"] = self._scenario_subtitle(project.scenario)
        data["description"] = (
            f"该知识库与项目“{project.name}”绑定，用于在项目范围内组织概念、资料与知识关系，"
            "避免系统级单一方向知识对所有项目造成耦合。"
        )
        return data

    def _merge_overlay(self, data: Dict, overlay: Dict) -> Dict:
        custom_categories = overlay.get("categories", [])
        custom_concepts = overlay.get("concepts", [])
        custom_sources = overlay.get("sources", [])
        custom_relations = overlay.get("relations", [])
        deleted_concepts = set(overlay.get("deleted_concept_ids", []))

        if custom_concepts and not any(category["id"] == "custom" for category in data["categories"] + custom_categories):
            custom_categories.insert(0, {
                "id": "custom",
                "title": "项目自定义概念",
                "description": "由用户或项目知识图谱扩展出的领域概念。",
                "concept_ids": [],
            })

        data["concepts"] = [
            concept for concept in data["concepts"]
            if concept["id"] not in deleted_concepts
        ]
        existing_concepts = {concept["id"]: concept for concept in data["concepts"]}
        for concept in custom_concepts:
            if concept.get("id"):
                existing_concepts[concept["id"]] = concept
        data["concepts"] = list(existing_concepts.values())

        existing_categories = {category["id"]: category for category in data["categories"]}
        for category in custom_categories:
            if category.get("id"):
                existing_categories[category["id"]] = category
        data["categories"] = list(existing_categories.values())

        concept_ids_by_category = {}
        for concept in data["concepts"]:
            concept_ids_by_category.setdefault(concept.get("category") or "custom", []).append(concept["id"])
        for category in data["categories"]:
            merged_ids = list(dict.fromkeys([
                *category.get("concept_ids", []),
                *concept_ids_by_category.get(category["id"], []),
            ]))
            category["concept_ids"] = [cid for cid in merged_ids if cid in existing_concepts]

        source_by_id = {source["id"]: source for source in data["sources"]}
        for source in custom_sources:
            if source.get("id"):
                source_by_id[source["id"]] = source
        data["sources"] = list(source_by_id.values())

        relation_keys = {(r["source_id"], r["predicate"], r["target_id"]) for r in data["relations"]}
        for relation in custom_relations:
            key = (relation.get("source_id"), relation.get("predicate"), relation.get("target_id"))
            if all(key) and key not in relation_keys:
                data["relations"].append(relation)
                relation_keys.add(key)
        return data

    def _with_stats(self, data: Dict) -> Dict:
        data["stats"] = {
            "categories": len(data["categories"]),
            "concepts": len(data["concepts"]),
            "sources": len(data["sources"]),
            "relations": len(data["relations"]),
        }
        return data

    @staticmethod
    def _is_robotics_project(project: models.Project) -> bool:
        name = (project.name or "").lower()
        keywords = [
            "机械臂",
            "机器人",
            "具身",
            "manipulation",
            "robot",
            "embodied",
            "franka",
            "ur5",
        ]
        return any(keyword in name for keyword in keywords)

    @staticmethod
    def _scenario_subtitle(scenario: models.ProjectScenario) -> str:
        mapping = {
            models.ProjectScenario.review: "综述导向：沉淀概念、方法谱系与代表工作",
            models.ProjectScenario.benchmark: "对比导向：围绕数据、指标、基线与实验协议组织知识",
            models.ProjectScenario.gap: "探索导向：聚焦未覆盖问题、失败模式与研究空白",
            models.ProjectScenario.general: "通用导向：支持多方向项目的概念与证据组织",
        }
        return mapping.get(scenario, mapping[models.ProjectScenario.general])

    def get_overview(self, project: models.Project) -> Dict:
        data = self._base_for_project(project)
        data = self._merge_overlay(data, self._load_project_overlay(project.id))
        return self._with_stats(data)

    def upsert_concept(self, project: models.Project, payload: Dict) -> Dict:
        overlay = self._load_project_overlay(project.id)
        concepts = overlay.setdefault("concepts", [])
        categories = overlay.setdefault("categories", [])
        concept_id = (payload.get("id") or self._slug(payload.get("name", ""))).strip()
        base_ids = {concept["id"] for concept in self._base_for_project(project)["concepts"]}
        if concept_id in base_ids:
            concept_id = f"custom-{concept_id}"

        category_id = payload.get("category") or "custom"
        concept = {
            "id": concept_id,
            "name": payload.get("name", "").strip(),
            "aliases": payload.get("aliases", []),
            "category": category_id,
            "summary": payload.get("summary", "").strip(),
            "prerequisites": payload.get("prerequisites", []),
            "related": payload.get("related", []),
            "source_ids": payload.get("source_ids", []),
            "key_questions": payload.get("key_questions", []),
        }
        if not concept["name"]:
            raise ValueError("Concept name cannot be empty")

        replaced = False
        for idx, row in enumerate(concepts):
            if row.get("id") == concept_id:
                concepts[idx] = concept
                replaced = True
                break
        if not replaced:
            concepts.append(concept)

        deleted = set(overlay.get("deleted_concept_ids", []))
        deleted.discard(concept_id)
        overlay["deleted_concept_ids"] = sorted(deleted)

        if not any(category.get("id") == category_id for category in categories):
            categories.append({
                "id": category_id,
                "title": "项目自定义概念" if category_id == "custom" else category_id,
                "description": "项目级可编辑领域概念。",
                "concept_ids": [concept_id],
            })
        else:
            for category in categories:
                if category.get("id") == category_id:
                    category["concept_ids"] = list(dict.fromkeys([*category.get("concept_ids", []), concept_id]))

        self._save_project_overlay(project.id, overlay)
        return self.get_overview(project)

    def delete_concept(self, project: models.Project, concept_id: str) -> Dict:
        overlay = self._load_project_overlay(project.id)
        overlay["concepts"] = [
            concept for concept in overlay.get("concepts", [])
            if concept.get("id") != concept_id
        ]
        deleted = set(overlay.get("deleted_concept_ids", []))
        base_ids = {concept["id"] for concept in self._base_for_project(project)["concepts"]}
        if concept_id in base_ids:
            deleted.add(concept_id)
        overlay["deleted_concept_ids"] = sorted(deleted)
        for category in overlay.get("categories", []):
            category["concept_ids"] = [
                cid for cid in category.get("concept_ids", [])
                if cid != concept_id
            ]
        self._save_project_overlay(project.id, overlay)
        return self.get_overview(project)

    def suggest_concepts_from_kg(self, db, project: models.Project, limit: int = 20) -> Dict:
        overview = self.get_overview(project)
        existing = {
            item.lower()
            for concept in overview["concepts"]
            for item in [concept["name"], concept["id"], *concept.get("aliases", [])]
            if item
        }
        paper_ids = [
            pid for (pid,) in db.query(models.Paper.id).filter(models.Paper.project_id == project.id).all()
        ]
        if not paper_ids:
            return {"items": [], "total": 0}

        rows = (
            db.query(models.KGEntity)
            .join(
                models.KGStatement,
                (models.KGStatement.subject_entity_id == models.KGEntity.id) |
                (models.KGStatement.object_entity_id == models.KGEntity.id),
            )
            .filter(models.KGStatement.paper_id.in_(paper_ids))
            .all()
        )
        counts = {}
        for entity in rows:
            counts[entity.id] = counts.get(entity.id, 0) + 1

        suggestions = []
        category_by_type = {
            "Method": "methods",
            "Dataset": "data-benchmarks",
            "Metric": "evaluation",
            "Task": "tasks",
            "Platform": "platforms",
        }
        seen = set()
        for entity in rows:
            if entity.id in seen:
                continue
            seen.add(entity.id)
            name_key = (entity.display_name or entity.canonical_name or "").lower()
            canonical_key = (entity.canonical_name or "").lower()
            already = name_key in existing or canonical_key in existing
            suggestions.append({
                "entity_id": entity.id,
                "entity_type": entity.entity_type,
                "name": entity.display_name,
                "canonical_name": entity.canonical_name,
                "suggested_category": category_by_type.get(entity.entity_type, "custom"),
                "aliases": [entity.canonical_name] if entity.canonical_name != entity.display_name else [],
                "summary": f"从项目知识图谱中发现的 {entity.entity_type} 实体，可作为领域知识库概念维护。",
                "evidence_count": counts.get(entity.id, 0),
                "already_in_kb": already,
            })

        suggestions.sort(key=lambda item: (item["already_in_kb"], -item["evidence_count"], item["name"]))
        suggestions = suggestions[:limit]
        return {"items": suggestions, "total": len(suggestions)}

    @staticmethod
    def _tokenize(query: str) -> List[str]:
        tokens = re.findall(r"[A-Za-z0-9\-\u4e00-\u9fff]+", (query or "").lower())
        stop_words = {"the", "a", "an", "and", "or", "of", "to", "in", "is", "are", "what", "how", "what's"}
        return [token for token in tokens if token and token not in stop_words]

    @staticmethod
    def _score_text(query: str, tokens: List[str], *fields: str) -> int:
        query_lower = (query or "").lower()
        haystack = " ".join((field or "").lower() for field in fields)
        score = 0
        for field in fields:
            field_lower = (field or "").lower()
            if field_lower and field_lower in query_lower:
                score += 4
        for token in tokens:
            if token in haystack:
                score += 1
        return score

    @staticmethod
    def _explicit_match_count(query: str, fields: List[str]) -> int:
        query_lower = (query or "").lower()
        count = 0
        for field in fields:
            field_lower = (field or "").lower()
            if field_lower and field_lower in query_lower:
                count += 1
        return count

    def search(self, project: models.Project, query: str, limit: int = 5) -> Dict:
        data = self.get_overview(project)
        tokens = self._tokenize(query)

        concept_scores = []
        for concept in data["concepts"]:
            fields = [
                concept["name"],
                concept.get("summary", ""),
                " ".join(concept.get("aliases", [])),
                " ".join(concept.get("related", [])),
                " ".join(concept.get("key_questions", [])),
                concept.get("category", ""),
            ]
            explicit_count = self._explicit_match_count(query, [concept["name"], *concept.get("aliases", [])])
            score = self._score_text(query, tokens, *fields)
            if score > 0:
                concept_scores.append((explicit_count, score, concept))

        source_scores = []
        for source in data["sources"]:
            fields = [
                source["title"],
                source.get("summary", ""),
                source.get("why_it_matters", ""),
                " ".join(source.get("tags", [])),
                source.get("source_type", ""),
            ]
            score = self._score_text(query, tokens, *fields)
            if score > 0:
                source_scores.append((score, source))

        relation_scores = []
        concept_lookup = {concept["id"]: concept for concept in data["concepts"]}
        for relation in data["relations"]:
            source_concept = concept_lookup.get(relation["source_id"])
            target_concept = concept_lookup.get(relation["target_id"])
            fields = [
                relation.get("predicate", ""),
                relation.get("note", ""),
                source_concept["name"] if source_concept else "",
                target_concept["name"] if target_concept else "",
            ]
            score = self._score_text(query, tokens, *fields)
            if score > 0:
                relation_scores.append((score, relation))

        concept_scores.sort(key=lambda item: (item[0], item[1]), reverse=True)
        source_scores.sort(key=lambda item: item[0], reverse=True)
        relation_scores.sort(key=lambda item: item[0], reverse=True)

        matched_concepts = [item[2] for item in concept_scores[:limit]]
        matched_sources = [item[1] for item in source_scores[:limit]]
        matched_relations = [item[1] for item in relation_scores[:limit]]

        answer = self._build_answer(query, matched_concepts, matched_sources, matched_relations, data)
        return {
            "query": query,
            "answer": answer,
            "matched_concepts": matched_concepts,
            "matched_sources": matched_sources,
            "matched_relations": matched_relations,
            "suggested_questions": data["highlight_questions"][:4],
            "stats": data["stats"],
        }

    def _build_answer(self, query: str, concepts: List[Dict], sources: List[Dict], relations: List[Dict], data: Dict) -> str:
        query_lower = (query or "").lower()
        if ("区别" in query_lower or "对比" in query_lower or "compare" in query_lower) and len(concepts) >= 2:
            first, second = concepts[0], concepts[1]
            return (
                f"{first['name']} 更偏向：{first['summary']}\n"
                f"{second['name']} 更偏向：{second['summary']}\n"
                "从这个知识库的组织方式看，前者通常代表基础能力或学习范式，后者更像把视觉、语言和动作统一起来的通用策略接口。"
            )

        if not concepts and not sources and not relations:
            top_categories = "、".join(category["title"] for category in data["categories"][:4])
            return (
                f"当前查询没有直接命中知识库中的具体条目，但这个方向的骨架已经覆盖了{top_categories}等部分。"
                "你可以继续问概念、方法、数据集、评测指标或某个代表系统。"
            )

        lines = []
        lines.append(f"与你的问题最相关的知识点：{ '、'.join(concept['name'] for concept in concepts[:3]) if concepts else '暂未命中概念' }。")

        if sources:
            source_titles = "、".join(source["title"] for source in sources[:4])
            lines.append(f"可优先参考的资料/基准：{source_titles}。")

        if relations:
            relation_snippets = []
            concept_lookup = {concept["id"]: concept for concept in data["concepts"]}
            for relation in relations[:3]:
                s = concept_lookup.get(relation["source_id"], {}).get("name", relation["source_id"])
                t = concept_lookup.get(relation["target_id"], {}).get("name", relation["target_id"])
                relation_snippets.append(f"{s} {relation['predicate']} {t}")
            lines.append(f"知识关系示例：{'；'.join(relation_snippets)}。")

        if any(word in (query or "") for word in ["如何", "怎么", "实现", "构建"]):
            lines.append(
                "实现这类知识库时，通常要把概念层、资料层和关系层分开维护，再用检索或图谱召回把证据拼起来。"
            )

        lines.append("如果你愿意，我可以继续把这个方向扩展成更完整的课程级知识库，加入更多公开论文、教程和工具链。")
        return "\n".join(lines)


def get_domain_kb_service() -> DomainKnowledgeBaseService:
    return DomainKnowledgeBaseService()
