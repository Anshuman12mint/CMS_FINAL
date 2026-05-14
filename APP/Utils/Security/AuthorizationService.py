from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from APP.CMS_BASICS.Login_resister.User import User
from APP.CMS_BASICS.Staff.Staff import Staff
from APP.CMS_BASICS.Staff.StaffRepository import StaffRepository
from APP.CMS_BASICS.Student.Student import Student
from APP.CMS_BASICS.Student.StudentRepository import StudentRepository
from APP.CMS_BASICS.Subject.Subject import Subject
from APP.CMS_BASICS.Subject.SubjectRepository import SubjectRepository
from APP.CMS_BASICS.Teacher.Teacher import Teacher
from APP.CMS_BASICS.Teacher.TeacherCourseRepository import TeacherCourseRepository
from APP.CMS_BASICS.Teacher.TeacherRepository import TeacherRepository
from APP.CMS_BASICS.Teacher.TeacherSubjectRepository import TeacherSubjectRepository


class AuthorizationService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.staffRepository = StaffRepository(session)
        self.studentRepository = StudentRepository(session)
        self.teacherRepository = TeacherRepository(session)
        self.subjectRepository = SubjectRepository(session)
        self.teacherCourseRepository = TeacherCourseRepository(session)
        self.teacherSubjectRepository = TeacherSubjectRepository(session)

    def roleOf(self, currentUser: User) -> str:
        return (currentUser.role or "").strip().lower()

    def isAdmin(self, currentUser: User) -> bool:
        return self.roleOf(currentUser) == "admin"

    def isStaff(self, currentUser: User) -> bool:
        return self.roleOf(currentUser) == "staff"

    def isTeacher(self, currentUser: User) -> bool:
        return self.roleOf(currentUser) == "teacher"

    def isStudent(self, currentUser: User) -> bool:
        return self.roleOf(currentUser) == "student"

    def isAdminOrStaff(self, currentUser: User) -> bool:
        return self.isAdmin(currentUser) or self.isStaff(currentUser)

    def ensureAdminOrStaff(self, currentUser: User, detail: str = "Access is denied") -> None:
        if not self.isAdminOrStaff(currentUser):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

    def resolveCurrentStudent(self, currentUser: User) -> Student | None:
        if currentUser.student is not None:
            return currentUser.student
        return self.studentRepository.findById(currentUser.studentId)

    def requireCurrentStudent(self, currentUser: User) -> Student:
        student = self.resolveCurrentStudent(currentUser)
        if student is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Student profile is not linked to this account")
        return student

    def resolveCurrentTeacher(self, currentUser: User) -> Teacher | None:
        if currentUser.teacher is not None:
            return currentUser.teacher
        return self.teacherRepository.findById(currentUser.teacherId)

    def requireCurrentTeacher(self, currentUser: User) -> Teacher:
        teacher = self.resolveCurrentTeacher(currentUser)
        if teacher is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher profile is not linked to this account")
        return teacher

    def resolveCurrentStaff(self, currentUser: User) -> Staff | None:
        if currentUser.staff is not None:
            return currentUser.staff
        return self.staffRepository.findById(currentUser.staffId)

    def requireCurrentStaff(self, currentUser: User) -> Staff:
        staff = self.resolveCurrentStaff(currentUser)
        if staff is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Staff profile is not linked to this account")
        return staff

    def getTeacherCourseCodes(self, currentUser: User) -> set[str]:
        teacher = self.resolveCurrentTeacher(currentUser)
        if teacher is None:
            return set()

        courseCodes = {assignment.courseCode for assignment in self.teacherCourseRepository.findByTeacherTeacherId(teacher.teacherId)}
        for assignment in self.teacherSubjectRepository.findByTeacherTeacherId(teacher.teacherId):
            subject = assignment.subject or self.subjectRepository.findById(assignment.subjectId)
            if subject is not None and subject.courseCode:
                courseCodes.add(subject.courseCode)
        return {courseCode for courseCode in courseCodes if courseCode}

    def getTeacherSubjectIds(self, currentUser: User) -> set[int]:
        teacher = self.resolveCurrentTeacher(currentUser)
        if teacher is None:
            return set()
        return {assignment.subjectId for assignment in self.teacherSubjectRepository.findByTeacherTeacherId(teacher.teacherId)}

    def canAccessCourse(self, currentUser: User, courseCode: str | None) -> bool:
        if self.isAdminOrStaff(currentUser):
            return True
        if courseCode is None:
            return False
        if self.isTeacher(currentUser):
            return courseCode in self.getTeacherCourseCodes(currentUser)
        if self.isStudent(currentUser):
            return self.requireCurrentStudent(currentUser).courseCode == courseCode
        return False

    def canAccessStudent(self, currentUser: User, student: Student) -> bool:
        if self.isAdminOrStaff(currentUser):
            return True
        if self.isStudent(currentUser):
            return self.requireCurrentStudent(currentUser).studentId == student.studentId
        if self.isTeacher(currentUser):
            return self.canAccessCourse(currentUser, student.courseCode)
        return False

    def ensureStudentAccess(self, currentUser: User, student: Student, detail: str = "Access is denied") -> None:
        if not self.canAccessStudent(currentUser, student):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

    def canAccessTeacher(self, currentUser: User, teacher: Teacher) -> bool:
        if self.isAdminOrStaff(currentUser):
            return True
        if self.isTeacher(currentUser):
            currentTeacher = self.requireCurrentTeacher(currentUser)
            return currentTeacher.teacherId == teacher.teacherId
        return False

    def ensureTeacherAccess(self, currentUser: User, teacher: Teacher, detail: str = "Access is denied") -> None:
        if not self.canAccessTeacher(currentUser, teacher):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

    def canAccessFeeStudent(self, currentUser: User, student: Student) -> bool:
        if self.isAdminOrStaff(currentUser):
            return True
        if self.isStudent(currentUser):
            return self.requireCurrentStudent(currentUser).studentId == student.studentId
        return False

    def ensureFeeStudentAccess(self, currentUser: User, student: Student, detail: str = "Access is denied") -> None:
        if not self.canAccessFeeStudent(currentUser, student):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

    def canAccessSubject(self, currentUser: User, subject: Subject) -> bool:
        if self.isAdminOrStaff(currentUser):
            return True
        if self.isTeacher(currentUser):
            assignedSubjects = self.getTeacherSubjectIds(currentUser)
            if subject.subjectId in assignedSubjects:
                return True
            return self.canAccessCourse(currentUser, subject.courseCode)
        if self.isStudent(currentUser):
            return self.requireCurrentStudent(currentUser).courseCode == subject.courseCode
        return False

    def ensureSubjectAccess(self, currentUser: User, subject: Subject, detail: str = "Access is denied") -> None:
        if not self.canAccessSubject(currentUser, subject):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

    def ensureAttendanceMutationAccess(self, currentUser: User, student: Student) -> None:
        if self.isAdminOrStaff(currentUser):
            return
        if self.isTeacher(currentUser) and self.canAccessCourse(currentUser, student.courseCode):
            return
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only staff, admins, or assigned teachers can manage attendance")

    def ensureMarkMutationAccess(self, currentUser: User, student: Student, subject: Subject) -> None:
        if self.isAdminOrStaff(currentUser):
            return
        if self.isTeacher(currentUser):
            if not self.canAccessCourse(currentUser, student.courseCode):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher is not assigned to this student's course")
            assignedSubjects = self.getTeacherSubjectIds(currentUser)
            if assignedSubjects and subject.subjectId not in assignedSubjects:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher is not assigned to this subject")
            return
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only staff, admins, or assigned teachers can manage marks")
