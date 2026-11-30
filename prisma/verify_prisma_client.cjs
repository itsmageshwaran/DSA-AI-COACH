/**
 * Database-backed Prisma ORM Client Verification Script.
 * Generates the Prisma Client from schema.sqlite.prisma, pushes schema to an
 * isolated SQLite database (prisma_verify.db), and executes transactional CRUD,
 * relational joins, groupBy aggregations, updates, and cascade deletes.
 */

const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

const prismaDir = __dirname;
const verifyDbPath = path.join(prismaDir, 'prisma_verify.db');
const verifyDbUrl = `file:${verifyDbPath}`;

function cleanupDb() {
  for (const suffix of ['', '-journal', '-wal', '-shm']) {
    const target = `${verifyDbPath}${suffix}`;
    if (fs.existsSync(target)) {
      fs.unlinkSync(target);
    }
  }
}

async function main() {
  cleanupDb();

  const prismaCliJs = path.join(prismaDir, 'node_modules', 'prisma', 'build', 'index.js');
  if (!fs.existsSync(prismaCliJs)) {
    throw new Error(`Prisma CLI not found at ${prismaCliJs}. Run npm install inside prisma/ first.`);
  }

  const env = {
    ...process.env,
    DATABASE_URL: process.env.DATABASE_URL || 'postgresql://postgres:postgres@localhost:5432/dsa_coach',
    PRISMA_VERIFY_DATABASE_URL: verifyDbUrl,
  };
  const execOpts = { cwd: prismaDir, env, stdio: 'pipe' };

  execFileSync(process.execPath, [prismaCliJs, 'validate', '--schema=schema.prisma'], execOpts);
  execFileSync(process.execPath, [prismaCliJs, 'generate', '--schema=schema.sqlite.prisma'], execOpts);
  execFileSync(
    process.execPath,
    [prismaCliJs, 'db', 'push', '--schema=schema.sqlite.prisma', '--skip-generate', '--accept-data-loss'],
    execOpts,
  );

  const { PrismaClient } = require(path.join(prismaDir, 'node_modules', '.prisma', 'sqlite-client'));
  const prisma = new PrismaClient({ datasources: { db: { url: verifyDbUrl } } });

  try {
    // 1. Transactional creation across linked relational entities
    const seeded = await prisma.$transaction(async (tx) => {
      const role = await tx.role.create({ data: { name: 'student', description: 'Learner role' } });
      const user = await tx.user.create({
        data: {
          email: 'prisma-verify@example.com',
          hashedPassword: '$2b$12$verifiedhashplaceholder',
          fullName: 'Prisma Verify User',
          roleId: role.id,
        },
      });
      const course = await tx.course.create({ data: { title: 'DSA Foundations' } });
      const mod = await tx.module.create({
        data: { courseId: course.id, title: 'Arrays & Hashing', order: 1 },
      });
      const concept = await tx.concept.create({ data: { name: 'Hash Tables' } });
      const lesson = await tx.lesson.create({
        data: { moduleId: mod.id, conceptId: concept.id, title: 'Two Sum Lesson', order: 1 },
      });
      const exercise = await tx.exercise.create({
        data: {
          lessonId: lesson.id,
          conceptId: concept.id,
          title: 'Two Sum',
          difficulty: 'easy',
        },
      });
      const submission = await tx.submission.create({
        data: {
          userId: user.id,
          exerciseId: exercise.id,
          code: 'def two_sum(nums, target): pass',
          status: 'passed',
          passed: true,
        },
      });
      const progress = await tx.progress.create({
        data: { userId: user.id, lessonId: lesson.id, completed: false, score: 0.5 },
      });
      return { role, user, course, mod, concept, lesson, exercise, submission, progress };
    });

    // 2. Relational join query (include)
    const fetchedUser = await prisma.user.findUnique({
      where: { id: seeded.user.id },
      include: {
        role: true,
        submissions: { include: { exercise: { include: { concept: true } } } },
        progress: true,
      },
    });
    assert.equal(fetchedUser.role.name, 'student');
    assert.equal(fetchedUser.submissions.length, 1);
    assert.equal(fetchedUser.submissions[0].exercise.concept.name, 'Hash Tables');

    // 3. Grouping / aggregation query
    const grouped = await prisma.exercise.groupBy({
      by: ['difficulty'],
      _count: { id: true },
    });
    assert.equal(grouped[0].difficulty, 'easy');
    assert.equal(grouped[0]._count.id, 1);

    // 4. Update & readback
    const updatedProgress = await prisma.progress.update({
      where: { userId_lessonId: { userId: seeded.user.id, lessonId: seeded.lesson.id } },
      data: { completed: true, score: 1.0 },
    });
    assert.equal(updatedProgress.completed, true);
    assert.equal(updatedProgress.score, 1.0);

    // 5. Cascade delete check (Course -> Module -> Lesson)
    await prisma.course.delete({ where: { id: seeded.course.id } });
    const remainingLessons = await prisma.lesson.count({ where: { id: seeded.lesson.id } });
    assert.equal(remainingLessons, 0);

    console.log('[PASS] Prisma Client DB-backed transaction, relational include, groupBy, update, and cascade delete verified.');
  } finally {
    await prisma.$disconnect();
    cleanupDb();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
